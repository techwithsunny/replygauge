"""Layered private-request limits without retaining raw identifiers."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID

from .evaluation.sample_admission import RequestAdmissionStore


class PrivateRequestLimitExceeded(RuntimeError):
    def __init__(self, *, retry_after_seconds: int, scope: str) -> None:
        super().__init__(f"private_{scope}_rate_limit_exceeded")
        self.retry_after_seconds = retry_after_seconds
        self.scope = scope


class PrivateRequestAdmissionService:
    def __init__(
        self,
        *,
        store: RequestAdmissionStore,
        hash_salt: str,
        ip_request_limit: int,
        workspace_request_limit: int,
        window_seconds: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if (
            not hash_salt
            or ip_request_limit < 1
            or workspace_request_limit < 1
            or window_seconds < 1
        ):
            raise ValueError("private admission settings must be positive and non-empty")
        self._store = store
        self._hash_salt = hash_salt
        self._ip_request_limit = ip_request_limit
        self._workspace_request_limit = workspace_request_limit
        self._window_seconds = window_seconds
        self._clock = clock or (lambda: datetime.now(UTC))

    def admit(self, *, client_identity: str, workspace_id: UUID) -> None:
        now = self._clock()
        retry_after = max(
            1,
            self._window_seconds - (int(now.timestamp()) % self._window_seconds),
        )
        limits = (
            ("ip", client_identity, self._ip_request_limit),
            ("workspace", str(workspace_id), self._workspace_request_limit),
        )
        for scope, identity, limit in limits:
            allowed = self._store.consume(
                identity_hash=self._hash(scope, identity),
                action=f"private_{scope}_request",
                limit=limit,
                window_seconds=self._window_seconds,
                now=now,
            )
            if not allowed:
                raise PrivateRequestLimitExceeded(
                    retry_after_seconds=retry_after,
                    scope=scope,
                )

    def _hash(self, namespace: str, identity: str) -> str:
        return hashlib.sha256(
            f"{self._hash_salt}\x1f{namespace}\x1f{identity}".encode()
        ).hexdigest()
