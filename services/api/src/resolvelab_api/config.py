"""Environment-derived settings that never expose credential values."""

import os
from dataclasses import dataclass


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
    temporal_host: str = "temporal"
    temporal_port: int = 7233

    @classmethod
    def from_environment(cls) -> "Settings":
        return cls(
            environment=os.getenv("RESOLVELAB_ENVIRONMENT", "development"),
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
            temporal_host=os.getenv("RESOLVELAB_TEMPORAL_HOST", "temporal"),
            temporal_port=_port("RESOLVELAB_TEMPORAL_PORT", 7233),
        )


def _port(name: str, default: int) -> int:
    value = int(os.getenv(name, str(default)))
    if not 1 <= value <= 65535:
        raise ValueError(f"{name} must be between 1 and 65535")
    return value
