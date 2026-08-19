"""Minimal JWT claim verification coverage."""

from types import SimpleNamespace
from typing import Any

import pytest
from resolvelab_api.auth import InvalidAccessToken, JwksTokenVerifier


class FakeJwksClient:
    def __init__(self, *_: object, **__: object) -> None:
        pass

    def get_signing_key_from_jwt(self, _: str) -> SimpleNamespace:
        return SimpleNamespace(key="synthetic-public-key")


def test_jwks_verifier_requires_boolean_email_verification_claim(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("resolvelab_api.auth.PyJWKClient", FakeJwksClient)
    payload: dict[str, Any] = {"sub": "synthetic-owner", "email_verified": True}
    monkeypatch.setattr("resolvelab_api.auth.jwt.decode", lambda *_args, **_kwargs: payload)
    verifier = JwksTokenVerifier(
        audience="resolvelab-api",
        issuer="https://app.example.test",
        jwks_url="https://app.example.test/api/auth/jwks",
    )

    verified = verifier.verify("synthetic-token")
    assert verified.subject == "synthetic-owner"
    assert verified.email_verified is True

    payload["email_verified"] = "true"
    with pytest.raises(InvalidAccessToken):
        verifier.verify("synthetic-token")
