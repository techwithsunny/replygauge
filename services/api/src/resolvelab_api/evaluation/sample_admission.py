"""Shared sample caching and privacy-safe fixed-window rate limiting."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from threading import Lock
from typing import Protocol

from psycopg import connect
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import SampleEvaluationReport, SampleRunRequest
from .runner import EvaluationRunner


class SampleRateLimitExceeded(RuntimeError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("sample_rate_limit_exceeded")
        self.retry_after_seconds = retry_after_seconds


class SampleDailyBudgetExceeded(RuntimeError):
    def __init__(self, retry_after_seconds: int) -> None:
        super().__init__("sample_daily_budget_exceeded")
        self.retry_after_seconds = retry_after_seconds


class SamplePublicDemoDisabled(RuntimeError):
    pass


class RequestAdmissionStore(Protocol):
    def consume(
        self,
        *,
        identity_hash: str,
        action: str,
        limit: int,
        window_seconds: int,
        now: datetime,
    ) -> bool: ...


class SampleAdmissionStore(RequestAdmissionStore, Protocol):
    def get_cached(self, *, cache_key: str, now: datetime) -> SampleEvaluationReport | None: ...

    def save_cached(
        self,
        *,
        cache_key: str,
        report: SampleEvaluationReport,
        expires_at: datetime,
    ) -> None: ...

    def close(self) -> None: ...


@dataclass(frozen=True, slots=True)
class SampleRunResult:
    report: SampleEvaluationReport
    cached: bool


class SampleRunService:
    def __init__(
        self,
        *,
        runner: EvaluationRunner,
        store: SampleAdmissionStore,
        hash_salt: str,
        request_limit: int = 10,
        window_seconds: int = 60,
        cache_seconds: int = 3600,
        daily_execution_limit: int = 500,
        enabled: bool = True,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if (
            not hash_salt
            or request_limit < 1
            or window_seconds < 1
            or cache_seconds < 1
            or daily_execution_limit < 1
        ):
            raise ValueError("sample admission settings must be positive and non-empty")
        self._runner = runner
        self._store = store
        self._hash_salt = hash_salt
        self._request_limit = request_limit
        self._window_seconds = window_seconds
        self._cache_seconds = cache_seconds
        self._daily_execution_limit = daily_execution_limit
        self._enabled = enabled
        self._clock = clock or (lambda: datetime.now(UTC))

    def run(self, request: SampleRunRequest, *, client_identity: str) -> SampleRunResult:
        if not self._enabled:
            raise SamplePublicDemoDisabled("sample_public_demo_disabled")
        now = self._clock()
        identity_hash = _identity_hash(self._hash_salt, "sample_ip", client_identity)
        allowed = self._store.consume(
            identity_hash=identity_hash,
            action="sample_run",
            limit=self._request_limit,
            window_seconds=self._window_seconds,
            now=now,
        )
        if not allowed:
            retry_after = self._window_seconds - (int(now.timestamp()) % self._window_seconds)
            raise SampleRateLimitExceeded(max(1, retry_after))
        cache_key = _sample_cache_key(request)
        cached = self._store.get_cached(cache_key=cache_key, now=now)
        if cached is not None:
            return SampleRunResult(report=cached, cached=True)
        daily_allowed = self._store.consume(
            identity_hash=_identity_hash(
                self._hash_salt, "public_demo", "shared_daily_execution_budget"
            ),
            action="sample_daily_execution",
            limit=self._daily_execution_limit,
            window_seconds=86_400,
            now=now,
        )
        if not daily_allowed:
            retry_after = 86_400 - (int(now.timestamp()) % 86_400)
            raise SampleDailyBudgetExceeded(max(1, retry_after))
        report = self._runner.run_sample(request)
        self._store.save_cached(
            cache_key=cache_key,
            report=report,
            expires_at=now + timedelta(seconds=self._cache_seconds),
        )
        return SampleRunResult(report=report, cached=False)

    def close(self) -> None:
        self._store.close()


class InMemorySampleAdmissionStore:
    def __init__(self) -> None:
        self._buckets: dict[tuple[str, str, int, int], int] = {}
        self._cache: dict[str, tuple[datetime, SampleEvaluationReport]] = {}
        self._lock = Lock()

    def consume(
        self,
        *,
        identity_hash: str,
        action: str,
        limit: int,
        window_seconds: int,
        now: datetime,
    ) -> bool:
        window = int(now.timestamp()) // window_seconds
        with self._lock:
            stale = [
                key
                for key in self._buckets
                if key[1] == action and key[2] == window_seconds and key[3] < window - 2
            ]
            for key in stale:
                del self._buckets[key]
            key = (identity_hash, action, window_seconds, window)
            count = self._buckets.get(key, 0) + 1
            self._buckets[key] = count
            return count <= limit

    def get_cached(self, *, cache_key: str, now: datetime) -> SampleEvaluationReport | None:
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached is None:
                return None
            expires_at, report = cached
            if expires_at <= now:
                del self._cache[cache_key]
                return None
            return report

    def save_cached(
        self,
        *,
        cache_key: str,
        report: SampleEvaluationReport,
        expires_at: datetime,
    ) -> None:
        with self._lock:
            self._cache.setdefault(cache_key, (expires_at, report))

    def close(self) -> None:
        pass


class PostgresSampleAdmissionStore:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url

    def consume(
        self,
        *,
        identity_hash: str,
        action: str,
        limit: int,
        window_seconds: int,
        now: datetime,
    ) -> bool:
        window_epoch = int(now.timestamp()) // window_seconds * window_seconds
        window_started_at = datetime.fromtimestamp(window_epoch, tz=UTC)
        with connect(self._database_url, row_factory=dict_row) as connection:
            row = connection.execute(
                """
                INSERT INTO application.request_rate_limit_buckets (
                  identity_hash, action, window_started_at, request_count
                )
                VALUES (%s, %s, %s, 1)
                ON CONFLICT (identity_hash, action, window_started_at) DO UPDATE
                SET request_count = application.request_rate_limit_buckets.request_count + 1,
                    updated_at = now()
                RETURNING request_count
                """,
                (identity_hash, action, window_started_at),
            ).fetchone()
            connection.execute(
                """
                DELETE FROM application.request_rate_limit_buckets
                WHERE window_started_at < %s
                """,
                (now - timedelta(days=2),),
            )
        if row is None:
            raise RuntimeError("rate-limit update did not return a count")
        return int(row["request_count"]) <= limit

    def get_cached(self, *, cache_key: str, now: datetime) -> SampleEvaluationReport | None:
        with connect(self._database_url, row_factory=dict_row) as connection:
            row = connection.execute(
                """
                SELECT report_json
                FROM application.sample_run_cache
                WHERE cache_key = %s AND expires_at > %s
                """,
                (cache_key, now),
            ).fetchone()
        if row is None:
            return None
        return SampleEvaluationReport.model_validate(row["report_json"])

    def save_cached(
        self,
        *,
        cache_key: str,
        report: SampleEvaluationReport,
        expires_at: datetime,
    ) -> None:
        with connect(self._database_url) as connection:
            connection.execute(
                """
                INSERT INTO application.sample_run_cache (cache_key, report_json, expires_at)
                VALUES (%s, %s, %s)
                ON CONFLICT (cache_key) DO UPDATE
                SET report_json = EXCLUDED.report_json,
                    created_at = now(),
                    expires_at = EXCLUDED.expires_at
                WHERE application.sample_run_cache.expires_at <= now()
                """,
                (cache_key, Jsonb(report.model_dump(mode="json")), expires_at),
            )

    def close(self) -> None:
        pass


def _sample_cache_key(request: SampleRunRequest) -> str:
    canonical = json.dumps(
        {
            "contract": "sample-evaluation-v1",
            "request": request.model_dump(mode="json"),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _identity_hash(hash_salt: str, namespace: str, identity: str) -> str:
    return hashlib.sha256(f"{hash_salt}\x1f{namespace}\x1f{identity}".encode()).hexdigest()
