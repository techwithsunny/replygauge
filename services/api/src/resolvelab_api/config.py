"""Environment-derived settings that never expose credential values."""

import os
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Literal, cast

from pydantic import SecretStr

SITE_DAILY_LIMIT_NAME = "RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD"


@dataclass(frozen=True, slots=True)
class Settings:
    """Connectivity settings used by infrastructure health probes."""

    environment: str = "development"
    auth_audience: str = "resolvelab-api"
    auth_issuer: str = "http://localhost:3000"
    auth_jwks_url: str = "http://web:3000/api/auth/jwks"
    database_url: str = "postgresql://resolvelab:resolvelab-local-only@postgres:5432/resolvelab"
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    s3_host: str = "object-store"
    s3_port: int = 9000
    s3_access_key: str = "resolvelab-local"
    s3_secret_key: str = "resolvelab-local-only"  # noqa: S105 - isolated Compose fixture
    s3_bucket: str = "resolvelab-local"
    s3_public_endpoint: str = "localhost:9000"
    s3_region: str | None = None
    s3_secure: bool = False
    temporal_host: str = "temporal"
    temporal_port: int = 7233
    rate_limit_hash_salt: str = "resolvelab-local-rate-limit-salt"
    sample_rate_limit_requests: int = 10
    sample_rate_limit_window_seconds: int = 60
    sample_cache_seconds: int = 3600
    sample_daily_execution_limit: int = 500
    public_sample_enabled: bool = True
    private_ip_rate_limit_requests: int = 120
    private_workspace_rate_limit_requests: int = 300
    private_rate_limit_window_seconds: int = 60
    launch_event_rate_limit_requests: int = 30
    launch_event_rate_limit_window_seconds: int = 60
    trust_proxy_headers: bool = False
    otel_exporter_otlp_endpoint: str | None = None
    telemetry_hash_salt: str = "resolvelab-local-telemetry-salt"
    model_provider: Literal["deterministic", "anthropic"] = "deterministic"
    anthropic_api_key: SecretStr | None = None
    # The most Claude may cost per UTC day across every workspace together.
    model_site_daily_limit_usd: Decimal = Decimal(1)

    def __post_init__(self) -> None:
        if self.model_provider not in {"deterministic", "anthropic"}:
            raise ValueError("RESOLVELAB_MODEL_PROVIDER must be deterministic or anthropic")
        if self.model_provider == "deterministic":
            return
        if not self.anthropic_api_key:
            raise ValueError("RESOLVELAB_ANTHROPIC_API_KEY is required for anthropic")

    @classmethod
    def from_environment(cls) -> "Settings":
        environment = os.getenv("RESOLVELAB_ENVIRONMENT", "development")
        rate_limit_hash_salt = os.getenv("RESOLVELAB_RATE_LIMIT_HASH_SALT")
        telemetry_hash_salt = os.getenv("RESOLVELAB_TELEMETRY_HASH_SALT")
        if environment in {"staging", "production"}:
            missing = [
                name
                for name, value in (
                    ("RESOLVELAB_RATE_LIMIT_HASH_SALT", rate_limit_hash_salt),
                    ("RESOLVELAB_TELEMETRY_HASH_SALT", telemetry_hash_salt),
                )
                if not value
            ]
            if missing:
                raise ValueError(f"{', '.join(missing)} required outside local development")
        model_provider = os.getenv("RESOLVELAB_MODEL_PROVIDER") or "deterministic"
        site_daily_limit = (os.getenv(SITE_DAILY_LIMIT_NAME) or "").strip()
        if (
            model_provider == "anthropic"
            and environment not in {"development", "test"}
            and not site_daily_limit
        ):
            # Sign-up is open there, so someone has to have chosen this number.
            raise ValueError(f"{SITE_DAILY_LIMIT_NAME} is required for anthropic here")
        anthropic_api_key = (os.getenv("RESOLVELAB_ANTHROPIC_API_KEY") or "").strip()
        return cls(
            environment=environment,
            model_provider=cast(Literal["deterministic", "anthropic"], model_provider),
            anthropic_api_key=SecretStr(anthropic_api_key) if anthropic_api_key else None,
            model_site_daily_limit_usd=_site_daily_limit(site_daily_limit or "1"),
            auth_audience=os.getenv("RESOLVELAB_AUTH_AUDIENCE", "resolvelab-api"),
            auth_issuer=os.getenv("RESOLVELAB_AUTH_ISSUER", "http://localhost:3000"),
            auth_jwks_url=os.getenv("RESOLVELAB_AUTH_JWKS_URL", "http://web:3000/api/auth/jwks"),
            database_url=os.getenv(
                "RESOLVELAB_DATABASE_URL",
                "postgresql://resolvelab:resolvelab-local-only@postgres:5432/resolvelab",
            ),
            postgres_host=os.getenv("RESOLVELAB_POSTGRES_HOST", "postgres"),
            postgres_port=_port("RESOLVELAB_POSTGRES_PORT", 5432),
            s3_host=os.getenv("RESOLVELAB_S3_HOST", "object-store"),
            s3_port=_port("RESOLVELAB_S3_PORT", 9000),
            s3_access_key=os.getenv("RESOLVELAB_S3_ACCESS_KEY", "resolvelab-local"),
            s3_secret_key=os.getenv("RESOLVELAB_S3_SECRET_KEY", "resolvelab-local-only"),
            s3_bucket=os.getenv("RESOLVELAB_S3_BUCKET", "resolvelab-local"),
            s3_public_endpoint=os.getenv("RESOLVELAB_S3_PUBLIC_ENDPOINT", "localhost:9000"),
            s3_region=os.getenv("RESOLVELAB_S3_REGION") or None,
            s3_secure=_boolean("RESOLVELAB_S3_SECURE", False),
            temporal_host=os.getenv("RESOLVELAB_TEMPORAL_HOST", "temporal"),
            temporal_port=_port("RESOLVELAB_TEMPORAL_PORT", 7233),
            rate_limit_hash_salt=(rate_limit_hash_salt or "resolvelab-local-rate-limit-salt"),
            sample_rate_limit_requests=_positive_int("RESOLVELAB_SAMPLE_RATE_LIMIT_REQUESTS", 10),
            sample_rate_limit_window_seconds=_positive_int(
                "RESOLVELAB_SAMPLE_RATE_LIMIT_WINDOW_SECONDS", 60
            ),
            sample_cache_seconds=_positive_int("RESOLVELAB_SAMPLE_CACHE_SECONDS", 3600),
            sample_daily_execution_limit=_positive_int(
                "RESOLVELAB_SAMPLE_DAILY_EXECUTION_LIMIT", 500
            ),
            public_sample_enabled=_boolean("RESOLVELAB_PUBLIC_SAMPLE_ENABLED", True),
            private_ip_rate_limit_requests=_positive_int(
                "RESOLVELAB_PRIVATE_IP_RATE_LIMIT_REQUESTS", 120
            ),
            private_workspace_rate_limit_requests=_positive_int(
                "RESOLVELAB_PRIVATE_WORKSPACE_RATE_LIMIT_REQUESTS", 300
            ),
            private_rate_limit_window_seconds=_positive_int(
                "RESOLVELAB_PRIVATE_RATE_LIMIT_WINDOW_SECONDS", 60
            ),
            launch_event_rate_limit_requests=_positive_int(
                "RESOLVELAB_LAUNCH_EVENT_RATE_LIMIT_REQUESTS", 30
            ),
            launch_event_rate_limit_window_seconds=_positive_int(
                "RESOLVELAB_LAUNCH_EVENT_RATE_LIMIT_WINDOW_SECONDS", 60
            ),
            trust_proxy_headers=_boolean("RESOLVELAB_TRUST_PROXY_HEADERS", False),
            otel_exporter_otlp_endpoint=(
                os.getenv("RESOLVELAB_OTEL_EXPORTER_OTLP_ENDPOINT") or None
            ),
            telemetry_hash_salt=(telemetry_hash_salt or "resolvelab-local-telemetry-salt"),
        )


def _site_daily_limit(raw: str) -> Decimal:
    message = f"{SITE_DAILY_LIMIT_NAME} must be a dollar amount above 0 and at most 100"
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise ValueError(message) from None
    if not value.is_finite() or not 0 < value <= 100:
        raise ValueError(message)
    return value


def _port(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= 65535:
        raise ValueError(f"{name} must be between 1 and 65535")
    return value


def _boolean(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no"}:
        return False
    raise ValueError(f"{name} must be true or false")


def _positive_int(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= 86_400:
        raise ValueError(f"{name} must be between 1 and 86400")
    return value
