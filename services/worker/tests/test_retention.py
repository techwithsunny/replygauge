from datetime import UTC, datetime, timedelta
from uuid import UUID

from resolvelab_worker.retention import RetentionObligation, RetentionSweeper


class FakeRepository:
    def __init__(self, obligations: tuple[RetentionObligation, ...]) -> None:
        self.obligations = obligations
        self.completed: list[tuple[RetentionObligation, bool]] = []
        self.expired: list[RetentionObligation] = []
        self.failures: list[tuple[RetentionObligation, str]] = []

    def due(self, *, now: datetime, limit: int) -> tuple[RetentionObligation, ...]:
        del now
        return self.obligations[:limit]

    def complete_raw(self, obligation: RetentionObligation, *, overdue: bool) -> None:
        self.completed.append((obligation, overdue))

    def expire_redacted(self, obligation: RetentionObligation) -> None:
        self.expired.append(obligation)

    def record_failure(self, obligation: RetentionObligation, *, failure_code: str) -> None:
        self.failures.append((obligation, failure_code))


class FakeObjectStore:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.deleted: list[str] = []

    def delete(self, object_key: str) -> None:
        if self.fail:
            raise RuntimeError("synthetic storage failure")
        self.deleted.append(object_key)


def obligation(kind: str, *, overdue: bool) -> RetentionObligation:
    now = datetime(2026, 8, 18, tzinfo=UTC)
    return RetentionObligation(
        kind="raw" if kind == "raw" else "redacted",
        workspace_id=UUID("10000000-0000-4000-8000-000000000001"),
        dataset_id=UUID("30000000-0000-4000-8000-000000000003"),
        object_key="raw/opaque.csv" if kind == "raw" else None,
        due_at=now - timedelta(minutes=1) if overdue else now,
    )


def test_overdue_raw_object_is_deleted_and_emits_safe_alert() -> None:
    item = obligation("raw", overdue=True)
    repository = FakeRepository((item,))
    objects = FakeObjectStore()
    report = RetentionSweeper(repository, objects).sweep(now=datetime(2026, 8, 18, tzinfo=UTC))

    assert objects.deleted == ["raw/opaque.csv"]
    assert repository.completed == [(item, True)]
    assert report.completed == 1
    assert report.alerts[0].code == "raw_deletion_overdue"
    assert not hasattr(report.alerts[0], "object_key")


def test_failed_delete_stays_due_for_retry_with_stable_error_code() -> None:
    item = obligation("raw", overdue=True)
    repository = FakeRepository((item,))
    report = RetentionSweeper(repository, FakeObjectStore(fail=True)).sweep(
        now=datetime(2026, 8, 18, tzinfo=UTC)
    )

    assert report.failed == 1
    assert repository.failures == [(item, "raw_object_delete_failed")]


def test_redacted_retention_expiry_removes_primary_rows() -> None:
    item = obligation("redacted", overdue=False)
    repository = FakeRepository((item,))
    report = RetentionSweeper(repository, FakeObjectStore()).sweep(
        now=datetime(2026, 8, 18, tzinfo=UTC)
    )

    assert report.completed == 1
    assert repository.expired == [item]
