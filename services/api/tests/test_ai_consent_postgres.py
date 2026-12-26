"""Consent, deletion, and spending rules for Claude, through the API against PostgreSQL.

Claude is a fake HTTP server here, so a call counts as sent only if it reached the wire.
"""

import json
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from decimal import Decimal
from threading import Barrier
from typing import Any, cast
from uuid import UUID, uuid4

import anthropic
import httpx2
import psycopg
import pytest
from draft_dataset import DATABASE_URL, SeededDataset, delete_seeded, seed_draft_dataset
from fastapi.testclient import TestClient
from psycopg import sql
from pydantic import SecretStr
from resolvelab_api import ai_consent, main
from resolvelab_api.auth import AuthenticatedSubject
from resolvelab_api.categories import DatasetDeleted, PostgresCategoryRepository
from resolvelab_api.config import Settings
from resolvelab_api.datasets import PostgresDatasetRepository
from resolvelab_api.held_out_evaluation import PostgresHeldOutEvaluationRepository
from resolvelab_api.main import create_app
from resolvelab_api.model_gateway import PostgresBudgetLedger
from resolvelab_api.model_gateway.budgets import BudgetReservation, BudgetReservationRejected
from resolvelab_api.model_gateway.claude_provider import ClaudeProvider
from resolvelab_api.object_storage import ObjectStore
from resolvelab_worker.privacy import DeterministicPrivacyService
from resolvelab_worker.retention import (
    PostgresRetentionRepository,
    RetentionObligation,
    RetentionSweeper,
)
from test_claude_provider import reply

pytestmark = pytest.mark.integration

LOCAL = "deterministic-fake-v1"
CANARY = "canaryquartz"
ANSWER = f"Open the {CANARY} menu and restart the widget."
QUESTION = f"The {CANARY} widget will not restart after setup"


class SubjectIsToken:
    def verify(self, token: str) -> AuthenticatedSubject:
        return AuthenticatedSubject(subject=token)


class NoObjects:
    def delete(self, object_key: str) -> None:
        del object_key


@dataclass
class Claude:
    """Records what was sent and answers with whatever the test asks for."""

    sent: list[str] = field(default_factory=list)
    answer: Callable[[dict[str, Any]], str] = lambda payload: drafted(payload)

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.sent.append(request.content.decode())
        content = json.loads(request.content)["messages"][0]["content"]
        prompt = content if isinstance(content, str) else content[0]["text"]
        line = next(item for item in prompt.splitlines() if item.startswith("INPUT_JSON="))
        return reply(self.answer(json.loads(line.removeprefix("INPUT_JSON="))))


def model_output(**changes: object) -> str:
    return json.dumps(
        {
            "contract_version": "1.0.0",
            "decision": "insufficient_evidence",
            "draft": None,
            "citations": [],
            "risk_flags": [],
            "missing_information": ["Synthetic gap"],
            "confidence_components": {
                "retrieval_coverage": 0,
                "answer_consistency": 0,
                "validation_score": 0,
                "risk_penalty": 0,
                "overall_score": 0,
            },
            **changes,
        }
    )


def drafted(payload: dict[str, Any]) -> str:
    evidence = payload["evidence"][0]
    return model_output(
        decision="draft_ready",
        draft=evidence["redacted_content"],
        citations=[
            {
                "contract_version": "1.0.0",
                "evidence_id": evidence["evidence_id"],
                "source_type": evidence["source_type"],
                "source_id": evidence["evidence_id"],
                "redacted_excerpt": evidence["redacted_content"],
                "claim_ids": ["draft-response"],
            }
        ],
        missing_information=[],
    )


@pytest.fixture
def claude() -> Claude:
    return Claude()


@pytest.fixture
def api(claude: Claude, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(
        main,
        "_model_provider",
        lambda _: ClaudeProvider(
            SecretStr("synthetic-key"),
            http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(claude)),
        ),
    )
    app = create_app(
        settings=replace(
            Settings(),
            database_url=DATABASE_URL,
            model_provider="anthropic",
            anthropic_api_key=SecretStr("synthetic-key"),
            # High, because every run of this suite adds to the same day.
            model_site_daily_limit_usd=Decimal(100),
        ),
        token_verifier=SubjectIsToken(),
        privacy_service=DeterministicPrivacyService({}),
        object_store=cast(ObjectStore, NoObjects()),
    )
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def data() -> Iterator[SeededDataset]:
    seeded = seed_draft_dataset(
        tuple((f"{ANSWER} Step {number}.", None) for number in range(12)), ticket_body=QUESTION
    )
    yield seeded
    delete_seeded(seeded.user_id)


def signed_in(data: SeededDataset) -> dict[str, str]:
    return {"Authorization": f"Bearer {data.user_id}"}


def consent_url(data: SeededDataset) -> str:
    return f"/api/v1/datasets/{data.dataset_id}/ai-consent"


def yes(api: TestClient, data: SeededDataset) -> dict[str, Any]:
    shown = api.get(consent_url(data), headers=signed_in(data)).json()
    return {"agree": True, **{key: shown[key] for key in ("wording_version", "approved_at")}}


def agree(api: TestClient, data: SeededDataset) -> None:
    response = api.post(consent_url(data), headers=signed_in(data), json=yes(api, data))
    assert response.status_code == 200
    assert response.json()["granted"] is True


def draft(api: TestClient, data: SeededDataset) -> dict[str, Any]:
    response = api.post(
        f"/api/v1/datasets/{data.dataset_id}/draft-decisions/generate",
        headers=signed_in(data),
        json={"category_id": str(data.category_id)},
    )
    assert response.status_code == 200, response.text
    return cast(dict[str, Any], response.json())


def run_sql(data: SeededDataset, statement: str, *params: object) -> list[tuple[Any, ...]]:
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, false)", (str(data.workspace_id),)
        )
        cursor = connection.execute(statement, params)
        return cursor.fetchall() if cursor.description else []


def tables_holding(text: str) -> list[str]:
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        names = connection.execute(
            "SELECT schemaname, tablename FROM pg_tables "
            "WHERE schemaname IN ('application', 'auth')"
        ).fetchall()
        return sorted(
            table
            for schema, table in names
            if connection.execute(
                sql.SQL("SELECT EXISTS (SELECT 1 FROM {} AS item WHERE item::text LIKE %s)").format(
                    sql.Identifier(schema, table)
                ),
                (f"%{text}%",),
            ).fetchone()
            == (True,)
        )


def test_an_approved_dataset_is_not_sent_until_someone_agrees(
    api: TestClient, claude: Claude, data: SeededDataset
) -> None:
    shown = api.get(consent_url(data), headers=signed_in(data)).json()
    assert (shown["available"], shown["granted"], shown["granted_at"]) == (True, False, None)

    assert draft(api, data)["model_configuration_id"] == LOCAL
    assert claude.sent == []

    agree(api, data)
    answer = draft(api, data)

    assert answer["model_configuration_id"] != LOCAL
    assert CANARY in answer["draft"]
    assert len(claude.sent) == 1
    # What the wording says is sent, and what it says is not.
    assert QUESTION in claude.sent[0]
    assert claude.sent[0].count(ANSWER) == 8
    assert "Synthetic draft fixture" not in claude.sent[0]
    for private in ("example.test", data.user_id, str(data.workspace_id), str(data.dataset_id)):
        assert private not in claude.sent[0]


def test_consent_needs_a_yes_to_the_current_words_from_the_owner(
    api: TestClient, data: SeededDataset
) -> None:
    good = yes(api, data)
    stranger = seed_draft_dataset((("Synthetic", None),))
    try:
        for headers, body, expected in (
            (signed_in(data), good | {"agree": False}, 422),
            (signed_in(data), {key: good[key] for key in good if key != "agree"}, 422),
            (signed_in(data), {"agree": True}, 422),
            (signed_in(data), good | {"wording_version": "2025-01-01.old"}, 409),
            # A form opened before the dataset was approved again.
            (signed_in(data), good | {"approved_at": "2025-01-01T00:00:00Z"}, 409),
            (signed_in(stranger), good, 404),
            ({}, good, 401),
        ):
            assert api.post(consent_url(data), headers=headers, json=body).status_code == expected
        assert api.get(consent_url(data), headers=signed_in(stranger)).status_code == 404
        assert api.delete(consent_url(data), headers=signed_in(stranger)).status_code == 404

        run_sql(
            data,
            "UPDATE application.datasets SET privacy_status = 'awaiting_approval' WHERE id = %s",
            data.dataset_id,
        )
        early = api.post(
            consent_url(data),
            headers=signed_in(data),
            json=good,
        )
        assert early.status_code == 409
        assert api.get(consent_url(data), headers=signed_in(data)).json()["granted"] is False
    finally:
        delete_seeded(stranger.user_id)


@pytest.mark.parametrize("change", ["withdrawn", "wording", "approval", "expired"])
def test_consent_stops_counting_when_it_is_withdrawn_or_out_of_date(
    api: TestClient,
    claude: Claude,
    data: SeededDataset,
    monkeypatch: pytest.MonkeyPatch,
    change: str,
) -> None:
    agree(api, data)
    if change == "withdrawn":
        for _ in range(2):
            gone = api.delete(consent_url(data), headers=signed_in(data))
            assert (gone.status_code, gone.json()["granted"]) == (200, False)
    elif change == "wording":
        monkeypatch.setattr(ai_consent, "CONSENT_VERSION", "2027-01-01.new")
    else:
        column = "privacy_approved_at" if change == "approval" else "retention_delete_due_at"
        run_sql(
            data,
            f"UPDATE application.datasets SET {column} = now() WHERE id = %s",  # noqa: S608
            data.dataset_id,
        )

    assert draft(api, data)["model_configuration_id"] == LOCAL
    assert claude.sent == []


def test_an_owner_can_find_every_dataset_they_agreed_to_share(
    api: TestClient, data: SeededDataset
) -> None:
    def listed(who: SeededDataset) -> Any:
        return api.get("/api/v1/ai-consents", headers=signed_in(who)).json()

    stranger = seed_draft_dataset((("Synthetic", None),))
    try:
        assert listed(data) == []
        agree(api, data)
        [found] = listed(data)
        assert found["dataset_id"] == str(data.dataset_id)
        assert found["name"] == "Synthetic draft fixture"
        assert found["uploaded_at"] <= found["agreed_at"]
        assert listed(stranger) == []
        api.delete(consent_url(data), headers=signed_in(data))
        assert listed(data) == []
    finally:
        delete_seeded(stranger.user_id)


@pytest.mark.parametrize("withdraw", [False, True])
def test_withdrawing_while_a_draft_runs_stops_its_next_call(
    api: TestClient, claude: Claude, data: SeededDataset, withdraw: bool
) -> None:
    def not_enough(_: dict[str, Any]) -> str:
        if withdraw:
            api.delete(consent_url(data), headers=signed_in(data))
        return model_output()

    claude.answer = not_enough
    agree(api, data)

    answer = draft(api, data)

    # Too little evidence makes the workflow search wider and ask a second time.
    assert len(claude.sent) == (1 if withdraw else 2)
    assert (answer["model_configuration_id"] == LOCAL) is withdraw
    assert len(answer["earlier_model_call_ids"]) == 1


def test_every_yes_and_withdrawal_is_kept_and_cannot_be_rewritten(
    api: TestClient, data: SeededDataset
) -> None:
    agree(api, data)
    api.delete(consent_url(data), headers=signed_in(data))
    api.delete(consent_url(data), headers=signed_in(data))
    agree(api, data)

    events = run_sql(
        data,
        """
        SELECT event_type, actor_user_id, evidence_json->>'wording_version',
               evidence_json->>'provider', created_at
        FROM application.audit_events WHERE dataset_id = %s ORDER BY created_at
        """,
        data.dataset_id,
    )
    assert [item[0] for item in events] == [
        "ai_consent.granted",
        "ai_consent.withdrawn",
        "ai_consent.granted",
    ]
    assert {item[1:4] for item in events} == {
        (data.user_id, ai_consent.CONSENT_VERSION, "anthropic")
    }
    for statement in (
        "UPDATE application.audit_events SET actor_user_id = 'someone' WHERE dataset_id = %s",
        "DELETE FROM application.audit_events WHERE dataset_id = %s",
    ):
        with pytest.raises(psycopg.errors.RaiseException, match="append_only"):
            run_sql(data, statement, data.dataset_id)


@pytest.mark.parametrize("ended_by", ["user", "retention", "during the call"])
def test_deleting_a_dataset_clears_its_text_everywhere_and_keeps_the_cost(
    api: TestClient,
    claude: Claude,
    data: SeededDataset,
    monkeypatch: pytest.MonkeyPatch,
    ended_by: str,
) -> None:
    def delete() -> None:
        gone = api.delete(f"/api/v1/datasets/{data.dataset_id}", headers=signed_in(data))
        assert gone.status_code == 200

    def delete_then_answer(payload: dict[str, Any]) -> str:
        delete()
        return drafted(payload)

    agree(api, data)
    if ended_by == "during the call":
        claude.answer = delete_then_answer
        failed = api.post(
            f"/api/v1/datasets/{data.dataset_id}/draft-decisions/generate",
            headers=signed_in(data),
            json={"category_id": str(data.category_id)},
        )
        assert failed.status_code >= 400
    else:
        draft(api, data)
        assert {"model_calls", "draft_decisions", "tickets"} <= set(tables_holding(CANARY))
        if ended_by == "user":
            delete()
        else:
            monkeypatch.setenv("RESOLVELAB_DATABASE_URL", DATABASE_URL)
            PostgresRetentionRepository().expire_redacted(
                RetentionObligation(
                    kind="redacted",
                    workspace_id=data.workspace_id,
                    dataset_id=data.dataset_id,
                    object_key=None,
                    due_at=datetime.now(UTC),
                )
            )

    assert tables_holding(CANARY) == []
    assert run_sql(
        data,
        "SELECT cost_usd, input_tokens, output_tokens, result_json "
        "FROM application.model_calls WHERE workspace_id = %s",
        data.workspace_id,
    ) == [(Decimal("0.014000"), 1_000, 500, None)]
    assert run_sql(
        data,
        "SELECT status, actual_cost_usd FROM application.budget_reservations "
        "WHERE workspace_id = %s",
        data.workspace_id,
    ) == [("settled", Decimal("0.014000"))]


def test_deletion_also_removes_text_that_was_still_being_saved(data: SeededDataset) -> None:
    repository = PostgresDatasetRepository(DATABASE_URL)
    with psycopg.connect(DATABASE_URL) as saving, ThreadPoolExecutor(1) as pool:
        # A privacy scan holds the dataset row while it writes tickets.
        saving.execute(
            "UPDATE application.datasets SET privacy_scanned_at = now() WHERE id = %s",
            (data.dataset_id,),
        )
        saving.execute(
            "INSERT INTO application.tickets (id, workspace_id, dataset_id, body) "
            "VALUES (%s, %s, %s, %s)",
            (uuid4(), data.workspace_id, data.dataset_id, CANARY),
        )
        deletion = pool.submit(
            repository.delete_dataset,
            workspace_id=data.workspace_id,
            dataset_id=data.dataset_id,
            actor_user_id=data.user_id,
        )
        with pytest.raises(TimeoutError):
            deletion.result(timeout=1)
        saving.commit()
        assert deletion.result(timeout=10) is not None
    repository.close()
    assert tables_holding(CANARY) == []


def test_an_analysis_that_finishes_after_deletion_is_not_stored(
    api: TestClient, data: SeededDataset
) -> None:
    gone = api.delete(f"/api/v1/datasets/{data.dataset_id}", headers=signed_in(data))
    assert gone.status_code == 200
    repository = PostgresCategoryRepository(DATABASE_URL)
    try:
        with pytest.raises(DatasetDeleted):
            repository.save_analysis(
                workspace_id=data.workspace_id,
                dataset_id=data.dataset_id,
                analysis=cast(Any, None),
                response=cast(Any, None),
            )
    finally:
        repository.close()


def test_expiry_does_not_wait_for_object_storage_once_the_file_is_gone(
    data: SeededDataset, monkeypatch: pytest.MonkeyPatch
) -> None:
    class Down:
        def delete(self, object_key: str) -> None:
            raise RuntimeError(object_key)

    monkeypatch.setenv("RESOLVELAB_DATABASE_URL", DATABASE_URL)
    run_sql(
        data,
        "UPDATE application.datasets SET retention_delete_due_at = '2020-01-01' WHERE id = %s",
        data.dataset_id,
    )
    RetentionSweeper(PostgresRetentionRepository(), Down()).sweep(
        now=datetime(2020, 1, 2, tzinfo=UTC)
    )
    assert tables_holding(CANARY) == []


def test_a_retry_cannot_use_consent_to_a_later_redaction(
    api: TestClient, claude: Claude, data: SeededDataset
) -> None:
    def approved_again(_: dict[str, Any]) -> str:
        run_sql(
            data,
            "UPDATE application.datasets SET privacy_approved_at = now() WHERE id = %s",
            data.dataset_id,
        )
        agree(api, data)
        return "not json"

    claude.answer = approved_again
    agree(api, data)

    assert draft(api, data)["model_configuration_id"] == LOCAL
    assert len(claude.sent) == 1


def test_expired_datasets_cannot_be_agreed_to_or_listed(
    api: TestClient, data: SeededDataset
) -> None:
    agree(api, data)
    body = yes(api, data)
    run_sql(
        data,
        "UPDATE application.datasets SET retention_delete_due_at = now() WHERE id = %s",
        data.dataset_id,
    )
    assert api.get("/api/v1/ai-consents", headers=signed_in(data)).json() == []
    late = api.post(consent_url(data), headers=signed_in(data), json=body)
    assert late.status_code == 409


@pytest.mark.parametrize("raw_deleted", [True, False])
def test_deletion_ends_consent_even_when_object_storage_is_down(
    api: TestClient,
    claude: Claude,
    data: SeededDataset,
    monkeypatch: pytest.MonkeyPatch,
    raw_deleted: bool,
) -> None:
    def down(*_: object) -> None:
        raise RuntimeError("synthetic outage")

    agree(api, data)
    if not raw_deleted:
        run_sql(
            data,
            "UPDATE application.datasets SET raw_deleted_at = NULL WHERE id = %s",
            data.dataset_id,
        )
    monkeypatch.setattr(NoObjects, "delete", down)
    gone = api.delete(f"/api/v1/datasets/{data.dataset_id}", headers=signed_in(data))

    if raw_deleted:
        assert gone.status_code == 200
    else:
        assert gone.status_code == 503
        shown = api.get(consent_url(data), headers=signed_in(data)).json()
        assert shown["granted"] is False
        # The sweeper finishes it once storage is back: the file first, then the rest.
        monkeypatch.undo()
        monkeypatch.setenv("RESOLVELAB_DATABASE_URL", DATABASE_URL)
        for _ in range(2):
            RetentionSweeper(PostgresRetentionRepository(), NoObjects()).sweep(
                now=datetime.now(UTC)
            )
    assert tables_holding(CANARY) == []
    assert claude.sent == []


def test_a_new_scan_clears_answers_written_from_the_old_one(
    api: TestClient, data: SeededDataset
) -> None:
    agree(api, data)
    draft(api, data)
    repository = PostgresDatasetRepository(DATABASE_URL)
    try:
        assert repository.save_privacy_scan(
            workspace_id=data.workspace_id,
            dataset_id=data.dataset_id,
            detector_version="synthetic-v2",
            mapping={"body": "body"},
            report={},
            rows=(),
        )
    finally:
        repository.close()
    assert "model_calls" not in tables_holding(CANARY)


def test_audit_records_go_after_365_days_and_not_before(
    api: TestClient, data: SeededDataset, monkeypatch: pytest.MonkeyPatch
) -> None:
    agree(api, data)
    run_sql(
        data,
        "INSERT INTO application.audit_events (id, workspace_id, dataset_id, actor_user_id, "
        "event_type, evidence_json, created_at) "
        "VALUES (%s, %s, %s, 'someone', 'synthetic.old', '{}', now() - interval '366 days')",
        uuid4(),
        data.workspace_id,
        data.dataset_id,
    )
    monkeypatch.setenv("RESOLVELAB_DATABASE_URL", DATABASE_URL)
    PostgresRetentionRepository().purge_audit_events()

    assert run_sql(
        data,
        "SELECT event_type FROM application.audit_events WHERE dataset_id = %s",
        data.dataset_id,
    ) == [("ai_consent.granted",)]


def test_a_paid_answer_that_was_rejected_still_counts_in_the_ticket_cost(
    api: TestClient, claude: Claude, data: SeededDataset
) -> None:
    def too_long(payload: dict[str, Any]) -> str:
        return json.dumps(json.loads(drafted(payload)) | {"draft": "x" * 2_001})

    agree(api, data)
    claude.answer = too_long
    failed = api.post(
        f"/api/v1/datasets/{data.dataset_id}/draft-decisions/generate",
        headers=signed_in(data),
        json={"category_id": str(data.category_id)},
    )
    assert failed.status_code >= 400
    assert len(claude.sent) == 1

    repository = PostgresHeldOutEvaluationRepository(DATABASE_URL)
    try:
        loaded = repository.load_inputs(
            workspace_id=data.workspace_id,
            dataset_id=data.dataset_id,
            generation_id=data.generation_id,
        )
        assert loaded is not None
        assert (loaded[1][0].decision, loaded[1][0].model_cost_usd) == (None, 0.014)
    finally:
        repository.close()


def test_failed_calls_count_in_the_cost_of_their_ticket_and_run(
    api: TestClient, claude: Claude, data: SeededDataset
) -> None:
    agree(api, data)
    claude.answer = lambda _: "not json"
    failed = api.post(
        f"/api/v1/datasets/{data.dataset_id}/draft-decisions/generate",
        headers=signed_in(data),
        json={"category_id": str(data.category_id)},
    )
    assert failed.status_code == 503
    claude.answer = drafted
    decision = draft(api, data)

    repository = PostgresHeldOutEvaluationRepository(DATABASE_URL)
    other_generation = uuid4()
    run_sql(
        data,
        """
        INSERT INTO application.workflow_candidate_runs
        SELECT (jsonb_populate_record(run, jsonb_build_object(
          'id', %s::text, 'generator_version', 'v2'
        ))).*
        FROM application.workflow_candidate_runs run WHERE run.id = %s
        """,
        str(other_generation),
        data.generation_id,
    )
    try:

        def case(generation_id: UUID) -> Any:
            loaded = repository.load_inputs(
                workspace_id=data.workspace_id,
                dataset_id=data.dataset_id,
                generation_id=generation_id,
            )
            assert loaded is not None
            return loaded[1][0]

        # Two bad answers at $0.014 each, then the one that worked.
        paid = case(data.generation_id)
        assert paid.model_cost_usd == pytest.approx(0.042)
        assert str(paid.decision.draft_decision_id) == decision["draft_decision_id"]
        # Another workflow for the same ticket is not scored on this one's draft or bill.
        other = case(other_generation)
        assert (other.decision, other.model_cost_usd) == (None, 0)
    finally:
        repository.close()


def reserve(ledger: PostgresBudgetLedger, data: SeededDataset, amount: str) -> BudgetReservation:
    return ledger.reserve(
        workspace_id=data.workspace_id,
        run_id=data.generation_id,
        request_fingerprint=uuid4().hex * 2,
        estimated_cost_usd=Decimal(amount),
        run_limit_usd=Decimal(1),
        workspace_daily_limit_usd=Decimal(5),
    )


def committed_today() -> Decimal:
    with psycopg.connect(DATABASE_URL) as connection:
        row = connection.execute(
            "SELECT committed_usd FROM application.model_spend_days "
            "WHERE day = (now() AT TIME ZONE 'UTC')::date"
        ).fetchone()
    return Decimal(0) if row is None else cast(Decimal, row[0])


def test_the_daily_cap_covers_all_workspaces_together_under_parallel_calls() -> None:
    workspaces = [seed_draft_dataset(()) for _ in range(10)]
    ledger = PostgresBudgetLedger(DATABASE_URL, site_daily_limit_usd=committed_today() + 1)
    start = Barrier(len(workspaces))

    def attempt(data: SeededDataset) -> BudgetReservation | str:
        start.wait(timeout=10)
        try:
            return reserve(ledger, data, "0.3")
        except BudgetReservationRejected as error:
            return error.code.value

    try:
        before = committed_today()
        with ThreadPoolExecutor(len(workspaces)) as pool:
            results = list(pool.map(attempt, workspaces))
        held = [item for item in results if isinstance(item, BudgetReservation)]
        assert len(held) == 3
        assert [item for item in results if isinstance(item, str)] == [
            "site_daily_limit_reached"
        ] * 7
        assert committed_today() == before + Decimal("0.9")

        # The real price replaces the reservation, and a call that was never billed gives it back.
        ledger.settle(reservation=held[0], actual_cost_usd=Decimal("0.05"))
        ledger.release(reservation=held[1], spent_usd=Decimal(0))
        ledger.release(reservation=held[2], spent_usd=Decimal("0.02"))
        assert committed_today() == before + Decimal("0.07")

        # Closing an account does not give the site its money back.
        for item in workspaces:
            delete_seeded(item.user_id)
        assert committed_today() == before + Decimal("0.07")
    finally:
        ledger.close()
        for item in workspaces:
            delete_seeded(item.user_id)


def test_run_total_leaves_out_calls_that_are_still_open(data: SeededDataset) -> None:
    ledger = PostgresBudgetLedger(DATABASE_URL, site_daily_limit_usd=Decimal(1_000))
    try:
        still_open = reserve(ledger, data, "0.4")
        totals = ledger.settle(
            reservation=reserve(ledger, data, "0.1"), actual_cost_usd=Decimal("0.02")
        )
        assert totals.run_cost_usd == Decimal("0.02")
        # The open one still holds its place under the run limit.
        with pytest.raises(BudgetReservationRejected, match="run_budget_exhausted"):
            reserve(ledger, data, "0.6")
        ledger.release(reservation=still_open, spent_usd=Decimal(0))
    finally:
        ledger.close()
