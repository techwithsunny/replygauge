"""The Claude adapter against a fake Anthropic server. No test opens a real connection."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

import anthropic
import httpx2
import pytest
from langsmith import utils as langsmith_utils
from pydantic import SecretStr
from resolvelab_api.config import Settings
from resolvelab_api.model_gateway import (
    CategoryNameInput,
    DeterministicFakeProvider,
    GatewayRequest,
    InMemoryBudgetLedger,
    InMemoryGatewayRepository,
    ModelCallTimedOut,
    ModelConsentMissing,
    ModelGateway,
    ModelGatewayError,
    ModelOperation,
    ModelProviderRejected,
    ModelRefused,
)
from resolvelab_api.model_gateway.claude_provider import ClaudeProvider
from resolvelab_worker.privacy import DeterministicPrivacyService

WORKSPACE_ID = UUID("10000000-0000-4000-8000-000000000001")
RUN_ID = UUID("20000000-0000-4000-8000-000000000002")
DATASET_ID = UUID("30000000-0000-4000-8000-000000000003")
VALID = '{"name":"Integration setup","rationale":"Supported by train terms."}'

Handler = Callable[[httpx2.Request], httpx2.Response]


FULL_USAGE = {"input_tokens": 1_000, "output_tokens": 500}


def reply(
    text: str, *, stop_reason: str = "end_turn", usage: dict[str, int] | None = FULL_USAGE
) -> httpx2.Response:
    return httpx2.Response(
        200,
        json={
            "id": "msg_synthetic",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-6",
            "content": [
                {"type": "thinking", "thinking": "", "signature": "synthetic"},
                {"type": "text", "text": text},
            ],
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": usage,
        },
    )


def claude_gateway(
    handler: Handler,
    *,
    ledger: InMemoryBudgetLedger | None = None,
    has_consent: Callable[[UUID, UUID, datetime], bool] | None,
) -> ModelGateway:
    provider = ClaudeProvider(
        SecretStr("synthetic-key"),
        http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)),
    )
    return ModelGateway(
        repository=InMemoryGatewayRepository(),
        privacy_service=DeterministicPrivacyService({}),
        provider=provider,
        budget_ledger=ledger,
        has_consent=has_consent,
    )


def run(handler: Handler, *, ledger: InMemoryBudgetLedger | None = None) -> Any:
    return claude_gateway(handler, ledger=ledger, has_consent=lambda *_: True).execute(request())


def request() -> GatewayRequest:
    return GatewayRequest(
        workspace_id=WORKSPACE_ID,
        run_id=RUN_ID,
        activity_id="name-category",
        operation=ModelOperation.CATEGORY_NAME,
        input=CategoryNameInput(category_id=RUN_ID, training_terms=["integration"]),
        dataset_id=DATASET_ID,
        approved_at=datetime(2026, 12, 25, tzinfo=UTC),
        budget_limit_usd=1,
    )


def spent(ledger: InMemoryBudgetLedger) -> Decimal:
    """What the run has used, read from the next reservation's running total."""
    probe = ledger.reserve(
        workspace_id=WORKSPACE_ID,
        run_id=RUN_ID,
        request_fingerprint="f" * 64,
        estimated_cost_usd=Decimal(0),
        run_limit_usd=Decimal(1),
        workspace_daily_limit_usd=Decimal(5),
    )
    return ledger.settle(reservation=probe, actual_cost_usd=Decimal(0)).run_cost_usd


def test_request_goes_to_anthropic_with_the_registry_limits_and_is_priced(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://elsewhere.example.test")
    seen: list[httpx2.Request] = []

    def handler(sent: httpx2.Request) -> httpx2.Response:
        seen.append(sent)
        return reply(VALID)

    result = run(handler)

    body = json.loads(seen[0].content)
    assert len(seen) == 1
    assert str(seen[0].url) == "https://api.anthropic.com/v1/messages"
    assert body["model"] == "claude-opus-5-6"
    assert body["max_tokens"] == 160
    assert body["output_config"] == {"effort": "low"}
    assert not {"temperature", "top_p", "top_k", "tools"} & body.keys()
    assert result.output.name == "Integration setup"
    # 1,000 tokens in at $4 per million and 500 out at $20 per million.
    assert result.usage.cost_usd == pytest.approx(0.014)


def test_second_attempt_carries_the_validation_error_and_both_are_paid_for() -> None:
    prompts: list[str] = []

    def handler(sent: httpx2.Request) -> httpx2.Response:
        prompts.append(str(json.loads(sent.content)["messages"][0]["content"]))
        return reply(VALID if len(prompts) == 2 else '{"name":""}')

    result = run(handler)

    assert "Schema validation failed at" not in prompts[0]
    assert "Schema validation failed at" in prompts[1]
    assert result.attempts == 2
    assert result.usage.cost_usd == pytest.approx(0.028)


@pytest.mark.parametrize("status", [400, 401, 429])
def test_rejected_request_is_not_retried_quoted_or_charged(status: int) -> None:
    calls: list[httpx2.Request] = []
    ledger = InMemoryBudgetLedger()

    def handler(sent: httpx2.Request) -> httpx2.Response:
        calls.append(sent)
        return httpx2.Response(status, json={"error": {"message": "synthetic private marker"}})

    with pytest.raises(ModelProviderRejected) as error:
        run(handler, ledger=ledger)

    assert len(calls) == 1
    assert "synthetic private marker" not in str(error.value)
    assert error.value.__cause__ is error.value.__context__ is None
    assert spent(ledger) == 0


def test_refusal_is_charged_once_and_not_asked_again() -> None:
    calls: list[httpx2.Request] = []
    ledger = InMemoryBudgetLedger()

    def handler(sent: httpx2.Request) -> httpx2.Response:
        calls.append(sent)
        return reply("", stop_reason="refusal")

    with pytest.raises(ModelRefused):
        run(handler, ledger=ledger)

    assert len(calls) == 1
    assert spent(ledger) == Decimal("0.014")


def test_lost_answers_are_charged_at_the_most_they_could_have_cost() -> None:
    def no_usage(_: httpx2.Request) -> httpx2.Response:
        return reply(VALID, usage=None)

    def half_usage(_: httpx2.Request) -> httpx2.Response:
        return reply(VALID, usage={"input_tokens": 1_000})

    def times_out(sent: httpx2.Request) -> httpx2.Response:
        raise httpx2.ReadTimeout("synthetic", request=sent)

    def overloaded(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(529, json={"error": {"message": "overloaded"}})

    for handler, expected in (
        (times_out, ModelCallTimedOut),
        (overloaded, ModelGatewayError),
        (no_usage, ModelGatewayError),
        (half_usage, ModelGatewayError),
    ):
        ledger = InMemoryBudgetLedger()
        with pytest.raises(expected):
            run(handler, ledger=ledger)
        # At least 2,000 input tokens and the 160 output tokens the prompt allows.
        assert spent(ledger) > Decimal("0.0112")


def test_failed_attempt_stays_paid_for_and_the_same_request_can_run_again() -> None:
    ledger = InMemoryBudgetLedger()
    with pytest.raises(ModelGatewayError):
        run(lambda _: reply("not json"), ledger=ledger)
    assert spent(ledger) == Decimal("0.028")

    run(lambda _: reply(VALID), ledger=ledger)

    assert ledger.settle(
        reservation=ledger.reserve(
            workspace_id=WORKSPACE_ID,
            run_id=RUN_ID,
            request_fingerprint="e" * 64,
            estimated_cost_usd=Decimal(0),
            run_limit_usd=Decimal(1),
            workspace_daily_limit_usd=Decimal(5),
        ),
        actual_cost_usd=Decimal(0),
    ).run_cost_usd == Decimal("0.042")


def test_unexpected_answers_are_not_quoted_followed_or_sent_back(
    caplog: pytest.LogCaptureFixture,
) -> None:
    sent: list[httpx2.Request] = []

    def broken_block(_: httpx2.Request) -> httpx2.Response:
        body = json.loads(reply(VALID).content)
        body["content"] = [{"type": "text", "text": {"synthetic private marker": 1}}]
        return httpx2.Response(200, json=body)

    def invented_field(request_sent: httpx2.Request) -> httpx2.Response:
        sent.append(request_sent)
        return reply('{"synthetic private marker":1}')

    with caplog.at_level("DEBUG"):
        for handler in (broken_block, invented_field):
            with pytest.raises(ModelGatewayError) as error:
                run(handler)
            assert "synthetic private marker" not in str(error.value)
            assert error.value.__context__ is None

    assert "unexpected field" in sent[1].content.decode()
    assert "synthetic private marker" not in sent[1].content.decode()
    assert "UNTRUSTED_INPUT_JSON_BEGIN" not in caplog.text


def test_redirects_are_not_followed() -> None:
    client = ClaudeProvider(SecretStr("synthetic-key"))._http_client

    assert client.follow_redirects is False


def test_ticket_text_is_not_traced_from_the_gateway_thread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tracing: list[object] = []
    monkeypatch.setenv("LANGSMITH_TRACING", "true")
    monkeypatch.setenv("LANGSMITH_API_KEY", "synthetic-key")
    langsmith_utils.get_env_var.cache_clear()

    def handler(_: httpx2.Request) -> httpx2.Response:
        tracing.append(langsmith_utils.tracing_is_enabled())
        return reply(VALID)

    try:
        assert langsmith_utils.tracing_is_enabled() is True
        run(handler)
    finally:
        monkeypatch.undo()
        langsmith_utils.get_env_var.cache_clear()

    assert tracing == [False]


@pytest.mark.parametrize("environment", ["staging", "production", "Production", "prod"])
def test_claude_is_off_until_chosen_and_production_also_needs_a_key_and_a_daily_cap(
    monkeypatch: pytest.MonkeyPatch, environment: str
) -> None:
    from resolvelab_api.main import _model_provider

    monkeypatch.setenv("RESOLVELAB_ENVIRONMENT", environment)
    monkeypatch.setenv("RESOLVELAB_RATE_LIMIT_HASH_SALT", "synthetic")
    monkeypatch.setenv("RESOLVELAB_TELEMETRY_HASH_SALT", "synthetic")
    monkeypatch.delenv("RESOLVELAB_MODEL_PROVIDER", raising=False)
    monkeypatch.delenv("RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD", raising=False)

    # A key by itself, or no key at all, leaves the built-in provider in place.
    for key in ("synthetic-key", ""):
        monkeypatch.setenv("RESOLVELAB_ANTHROPIC_API_KEY", key)
        assert isinstance(_model_provider(Settings.from_environment()), DeterministicFakeProvider)

    monkeypatch.setenv("RESOLVELAB_MODEL_PROVIDER", "anthropic")
    for limit in (None, "", " "):
        if limit is not None:
            monkeypatch.setenv("RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD", limit)
        monkeypatch.setenv("RESOLVELAB_ANTHROPIC_API_KEY", "synthetic-key")
        with pytest.raises(ValueError, match="RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD"):
            Settings.from_environment()
    for limit in ("0", "-1", "nan", "inf", "101", "one"):
        monkeypatch.setenv("RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD", limit)
        with pytest.raises(ValueError, match="RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD"):
            Settings.from_environment()

    monkeypatch.setenv("RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD", "1")
    monkeypatch.setenv("RESOLVELAB_ANTHROPIC_API_KEY", " ")
    with pytest.raises(ValueError, match="RESOLVELAB_ANTHROPIC_API_KEY is required"):
        Settings.from_environment()

    monkeypatch.setenv("RESOLVELAB_ANTHROPIC_API_KEY", "synthetic-key")
    settings = Settings.from_environment()
    assert isinstance(_model_provider(settings), ClaudeProvider)
    assert settings.model_site_daily_limit_usd == Decimal(1)
    assert "synthetic-key" not in repr(settings)

    monkeypatch.setenv("RESOLVELAB_MODEL_PROVIDER", "openai")
    with pytest.raises(ValueError, match="must be deterministic or anthropic"):
        Settings.from_environment()


@pytest.mark.parametrize(
    ("answer", "missing"),
    [(None, {}), (False, {}), (True, {"dataset_id": None}), (True, {"approved_at": None})],
)
def test_nothing_is_sent_without_consent_for_the_dataset(
    answer: bool | None, missing: dict[str, None]
) -> None:
    calls: list[httpx2.Request] = []

    def handler(sent: httpx2.Request) -> httpx2.Response:
        calls.append(sent)
        return reply(VALID)

    # Without a dataset or an approval there is nothing to ask about, so even a yes doesn't count.
    says = None if answer is None else lambda *_: answer
    with pytest.raises(ModelConsentMissing):
        claude_gateway(handler, has_consent=says).execute(request().model_copy(update=missing))

    assert calls == []


def test_consent_withdrawn_after_the_first_attempt_stops_the_second() -> None:
    calls: list[httpx2.Request] = []
    ledger = InMemoryBudgetLedger()

    def handler(sent: httpx2.Request) -> httpx2.Response:
        calls.append(sent)
        return reply("not json")

    with pytest.raises(ModelConsentMissing):
        claude_gateway(handler, ledger=ledger, has_consent=lambda *_: not calls).execute(request())

    assert len(calls) == 1
    assert spent(ledger) == Decimal("0.014")
