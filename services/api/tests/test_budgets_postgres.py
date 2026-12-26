"""PostgreSQL budget accounting integration coverage."""

import hashlib
import os
from decimal import Decimal
from uuid import UUID, uuid4

import psycopg
import pytest
from resolvelab_api.model_gateway import (
    CategoryNameInput,
    DeterministicFakeProvider,
    GatewayRequest,
    ModelGateway,
    ModelOperation,
    PostgresBudgetLedger,
    PostgresGatewayRepository,
    ProviderConfiguration,
)
from resolvelab_worker.privacy import DeterministicPrivacyService

DATABASE_URL = os.getenv(
    "RESOLVELAB_TEST_DATABASE_URL",
    "postgresql://resolvelab:resolvelab-local-only@localhost:5432/resolvelab",
)


def _seed_run() -> tuple[str, UUID, UUID, UUID]:
    suffix = uuid4().hex
    user_id = f"wp53-{suffix}"
    workspace_id = uuid4()
    dataset_id = uuid4()
    run_id = uuid4()
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(
            """
            INSERT INTO auth."user" (
              "id", "name", "email", "emailVerified", "createdAt", "updatedAt"
            )
            VALUES (%s, 'WP-5.3 integration', %s, true, now(), now())
            """,
            (user_id, f"{suffix}@example.test"),
        )
        connection.execute(
            "INSERT INTO application.workspaces (id, name, owner_user_id) VALUES (%s, %s, %s)",
            (workspace_id, "WP-5.3 integration", user_id),
        )
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, false)",
            (str(workspace_id),),
        )
        connection.execute(
            """
            INSERT INTO application.datasets (id, workspace_id, name, source_type)
            VALUES (%s, %s, 'Synthetic integration dataset', 'synthetic')
            """,
            (dataset_id, workspace_id),
        )
        connection.execute(
            """
            INSERT INTO application.evaluation_runs (
              id, workspace_id, dataset_id, status, budget_limit_usd
            )
            VALUES (%s, %s, %s, 'running', 1.000000)
            """,
            (run_id, workspace_id, dataset_id),
        )
    return user_id, workspace_id, dataset_id, run_id


@pytest.mark.integration
def test_gateway_cost_reconciles_and_duplicate_request_is_not_charged_twice() -> None:
    user_id, workspace_id, _, run_id = _seed_run()
    repository = PostgresGatewayRepository(DATABASE_URL)
    # High, because every run of this suite adds to the same day.
    ledger = PostgresBudgetLedger(DATABASE_URL, site_daily_limit_usd=Decimal(100))
    provider = DeterministicFakeProvider()
    provider.configuration = ProviderConfiguration(
        provider="metered_integration_fake",
        model="fixture-v1",
        configuration_id="wp53-pricing-v1",
        input_usd_per_million_tokens=Decimal("2.00"),
        output_usd_per_million_tokens=Decimal("8.00"),
        local=True,
    )
    gateway = ModelGateway(
        repository=repository,
        privacy_service=DeterministicPrivacyService({}),
        provider=provider,
        budget_ledger=ledger,
    )
    request = GatewayRequest(
        workspace_id=workspace_id,
        run_id=run_id,
        activity_id="wp53-category-name",
        operation=ModelOperation.CATEGORY_NAME,
        input=CategoryNameInput(
            category_id=uuid4(),
            training_terms=["synthetic", "configuration"],
        ),
        budget_limit_usd=1,
        run_budget_limit_usd=1,
        workspace_daily_quota_usd=5,
    )

    try:
        first = gateway.execute(request)
        repeated = gateway.execute(request)
        with psycopg.connect(DATABASE_URL) as connection:
            connection.execute(
                "SELECT set_config('resolvelab.workspace_id', %s, false)",
                (str(workspace_id),),
            )
            row = connection.execute(
                """
                SELECT
                  (SELECT count(*) FROM application.model_calls WHERE run_id = %s),
                  (SELECT count(*) FROM application.budget_reservations WHERE run_id = %s),
                  (SELECT cost_used_usd FROM application.evaluation_runs WHERE id = %s),
                  (SELECT sum(cost_usd) FROM application.model_calls WHERE run_id = %s),
                  (SELECT sum(actual_cost_usd) FROM application.budget_reservations
                    WHERE run_id = %s AND status = 'settled')
                """,
                (run_id, run_id, run_id, run_id, run_id),
            ).fetchone()

        assert repeated.cached is True
        assert repeated.model_call_id == first.model_call_id
        assert len(provider.requests) == 1
        assert row is not None
        assert row[0:2] == (1, 1)
        assert row[2] == row[3] == row[4]
        assert row[2] > 0
    finally:
        gateway.close()
        repository.close()
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))


@pytest.mark.integration
def test_postgres_ledger_blocks_run_budget_before_a_second_dispatch() -> None:
    user_id, workspace_id, _, run_id = _seed_run()
    # High, because every run of this suite adds to the same day.
    ledger = PostgresBudgetLedger(DATABASE_URL, site_daily_limit_usd=Decimal(1_000))
    first_fingerprint = hashlib.sha256(b"wp53-first-reservation").hexdigest()
    second_fingerprint = hashlib.sha256(b"wp53-second-reservation").hexdigest()
    try:
        first = ledger.reserve(
            workspace_id=workspace_id,
            run_id=run_id,
            request_fingerprint=first_fingerprint,
            estimated_cost_usd=Decimal("0.600000"),
            run_limit_usd=Decimal("1.000000"),
            workspace_daily_limit_usd=Decimal("5.000000"),
        )
        ledger.settle(reservation=first, actual_cost_usd=Decimal("0.400000"))

        with pytest.raises(RuntimeError, match="run_budget_exhausted"):
            ledger.reserve(
                workspace_id=workspace_id,
                run_id=run_id,
                request_fingerprint=second_fingerprint,
                estimated_cost_usd=Decimal("0.700000"),
                run_limit_usd=Decimal("1.000000"),
                workspace_daily_limit_usd=Decimal("5.000000"),
            )
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))
