"""Privacy-safe launch-event admission and aggregate recording."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime

from resolvelab_contracts import LaunchEventContract
from resolvelab_worker.telemetry import Telemetry

from .evaluation import RequestAdmissionStore


class LaunchEventRateLimitExceeded(RuntimeError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("launch_event_rate_limit_exceeded")
        self.retry_after_seconds = retry_after_seconds


class LaunchEventService:
    """Rate-limit by an opaque hash, then emit only allowlisted metric dimensions."""

    def __init__(
        self,
        *,
        store: RequestAdmissionStore,
        telemetry: Telemetry,
        hash_salt: str,
        request_limit: int,
        window_seconds: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if not hash_salt or request_limit < 1 or window_seconds < 1:
            raise ValueError("launch-event settings must be positive and non-empty")
        self._store = store
        self._telemetry = telemetry
        self._hash_salt = hash_salt
        self._request_limit = request_limit
        self._window_seconds = window_seconds
        self._clock = clock or (lambda: datetime.now(UTC))

    def record(self, event: LaunchEventContract, *, client_identity: str) -> None:
        now = self._clock()
        allowed = self._store.consume(
            identity_hash=self._hash(client_identity),
            action="launch_event",
            limit=self._request_limit,
            window_seconds=self._window_seconds,
            now=now,
        )
        if not allowed:
            retry_after = self._window_seconds - (int(now.timestamp()) % self._window_seconds)
            raise LaunchEventRateLimitExceeded(max(1, retry_after))
        self._telemetry.record_product_event(
            event.event_name.value,
            None if event.rating is None else event.rating.value,
        )

    def _hash(self, identity: str) -> str:
        return hashlib.sha256(
            f"{self._hash_salt}\x1flaunch_event_ip\x1f{identity}".encode()
        ).hexdigest()
