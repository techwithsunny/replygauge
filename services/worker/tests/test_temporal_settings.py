import pytest
from resolvelab_worker.temporal_worker import TemporalSettings


def test_temporal_settings_keep_local_development_account_free(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name in (
        "RESOLVELAB_ENVIRONMENT",
        "RESOLVELAB_TEMPORAL_ADDRESS",
        "RESOLVELAB_TEMPORAL_NAMESPACE",
        "RESOLVELAB_TEMPORAL_DEPLOYMENT",
        "RESOLVELAB_TEMPORAL_API_KEY",
        "RESOLVELAB_TEMPORAL_TLS",
    ):
        monkeypatch.delenv(name, raising=False)

    settings = TemporalSettings.from_environment()

    assert settings.address == "temporal:7233"
    assert settings.namespace == "default"
    assert settings.deployment == "local"
    assert settings.api_key is None
    assert settings.tls is False


def test_temporal_cloud_requires_tls_and_an_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RESOLVELAB_ENVIRONMENT", "production")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_DEPLOYMENT", "cloud")
    monkeypatch.delenv("RESOLVELAB_TEMPORAL_API_KEY", raising=False)
    monkeypatch.delenv("RESOLVELAB_TEMPORAL_TLS", raising=False)

    with pytest.raises(ValueError, match="TEMPORAL_API_KEY"):
        TemporalSettings.from_environment()

    monkeypatch.setenv("RESOLVELAB_TEMPORAL_API_KEY", "synthetic-test-key")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_TLS", "true")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_ADDRESS", "example.tmprl.cloud:7233")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_NAMESPACE", "resolvelab.production")

    settings = TemporalSettings.from_environment()

    assert settings.address == "example.tmprl.cloud:7233"
    assert settings.namespace == "resolvelab.production"
    assert settings.deployment == "cloud"
    assert settings.api_key == "synthetic-test-key"
    assert settings.tls is True


def test_private_network_temporal_is_allowed_only_at_the_internal_service(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RESOLVELAB_ENVIRONMENT", "production")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_DEPLOYMENT", "private_network")
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_ADDRESS", "temporal:7233")
    monkeypatch.delenv("RESOLVELAB_TEMPORAL_API_KEY", raising=False)
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_TLS", "false")

    settings = TemporalSettings.from_environment()

    assert settings.address == "temporal:7233"
    assert settings.deployment == "private_network"
    assert settings.api_key is None
    assert settings.tls is False

    monkeypatch.setenv("RESOLVELAB_TEMPORAL_ADDRESS", "temporal.example.test:7233")
    with pytest.raises(ValueError, match="private temporal:7233"):
        TemporalSettings.from_environment()


def test_production_rejects_an_implicit_local_temporal_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("RESOLVELAB_ENVIRONMENT", "production")
    monkeypatch.delenv("RESOLVELAB_TEMPORAL_DEPLOYMENT", raising=False)

    with pytest.raises(ValueError, match="cloud or private_network"):
        TemporalSettings.from_environment()


def test_temporal_tls_rejects_ambiguous_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("RESOLVELAB_TEMPORAL_TLS", "sometimes")

    with pytest.raises(ValueError, match="must be true or false"):
        TemporalSettings.from_environment()
