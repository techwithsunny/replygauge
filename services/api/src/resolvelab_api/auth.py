"""Verification boundary for short-lived Better Auth access tokens."""

from dataclasses import dataclass
from typing import Protocol

import jwt
from jwt import PyJWKClient


class InvalidAccessToken(Exception):
    """Raised when a bearer token cannot establish an authenticated subject."""


@dataclass(frozen=True, slots=True)
class AuthenticatedSubject:
    """Minimal authentication claims trusted across the web/API boundary."""

    subject: str
    email_verified: bool = False


class TokenVerifier(Protocol):
    """Provider-neutral access-token verification contract."""

    def verify(self, token: str) -> AuthenticatedSubject: ...


class JwksTokenVerifier:
    """Verify Ed25519 JWTs against Better Auth's public JWKS endpoint."""

    def __init__(self, *, audience: str, issuer: str, jwks_url: str) -> None:
        self._audience = audience
        self._issuer = issuer
        self._jwks_client = PyJWKClient(
            jwks_url,
            cache_keys=True,
            # Accept a rotated key within a second (the default waits 30), while made-up key IDs
            # still cannot force a refresh on every request.
            cooldown_duration=1,
            lifespan=300,
            timeout=5,
        )

    def verify(self, token: str) -> AuthenticatedSubject:
        try:
            signing_key = self._jwks_client.get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=["EdDSA"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["aud", "email_verified", "exp", "iat", "iss", "sub"]},
            )
            subject = payload.get("sub")
            if not isinstance(subject, str) or not subject.strip():
                raise InvalidAccessToken
            email_verified = payload.get("email_verified")
            if not isinstance(email_verified, bool):
                raise InvalidAccessToken
        except (jwt.PyJWTError, ValueError) as error:
            raise InvalidAccessToken from error

        return AuthenticatedSubject(subject=subject, email_verified=email_verified)
