"""Abuse-control environment configuration coverage."""

import pytest
from resolvelab_api.config import Settings


def test_abuse_controls_are_configurable_without_external_services(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RESOLVELAB_PUBLIC_SAMPLE_ENABLED", "false")
    monkeypatch.setenv("RESOLVELAB_SAMPLE_DAILY_EXECUTION_LIMIT", "17")
    monkeypatch.setenv("RESOLVELAB_PRIVATE_IP_RATE_LIMIT_REQUESTS", "23")
    monkeypatch.setenv("RESOLVELAB_PRIVATE_WORKSPACE_RATE_LIMIT_REQUESTS", "47")
    monkeypatch.setenv("RESOLVELAB_PRIVATE_RATE_LIMIT_WINDOW_SECONDS", "90")
    monkeypatch.setenv("RESOLVELAB_TRUST_PROXY_HEADERS", "true")

    settings = Settings.from_environment()

    assert settings.public_sample_enabled is False
    assert settings.sample_daily_execution_limit == 17
    assert settings.private_ip_rate_limit_requests == 23
    assert settings.private_workspace_rate_limit_requests == 47
    assert settings.private_rate_limit_window_seconds == 90
    assert settings.trust_proxy_headers is True


def test_invalid_kill_switch_value_fails_closed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESOLVELAB_PUBLIC_SAMPLE_ENABLED", "sometimes")

    with pytest.raises(ValueError, match="must be true or false"):
        Settings.from_environment()
