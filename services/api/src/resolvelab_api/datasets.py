"""Workspace-scoped persistence for upload lifecycle obligations."""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Any, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool


@dataclass(frozen=True, slots=True)
class UploadDataset:
    dataset_id: UUID
    workspace_id: UUID
    name: str
    raw_object_key: str
    declared_size_bytes: int
    content_type: str
    raw_delete_due_at: datetime
    validation_status: str
    content_hash: str | None = None
    mapping: dict[str, str] = field(default_factory=dict)
    privacy_status: str = "pending"
    redaction_version: str | None = None
    privacy_scan_mapping_hash: str | None = None
    raw_deleted_at: datetime | None = None
    retention_delete_due_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class PrivacyApprovalRecord:
    dataset_id: UUID
    approved_at: datetime
    approver_user_id: str
    dataset_hash: str
    mapping_hash: str
    redaction_version: str


@dataclass(frozen=True, slots=True)
class DatasetDeletionRecord:
    dataset_id: UUID
    completed_at: datetime
    raw_object_deleted: bool


class DatasetRepository(Protocol):
    def create_upload(
        self,
        *,
        dataset_id: UUID,
        workspace_id: UUID,
        name: str,
        raw_object_key: str,
        declared_size_bytes: int,
        content_type: str,
        raw_delete_due_at: datetime,
        actor_user_id: str,
    ) -> UploadDataset: ...

    def get_upload(self, workspace_id: UUID, dataset_id: UUID) -> UploadDataset | None: ...

    def save_validation(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        observed_size_bytes: int,
        content_hash: str,
        row_count: int,
        column_count: int,
        mapping: dict[str, str],
        report: dict[str, object],
        validation_status: str,
    ) -> bool: ...

    def save_privacy_scan(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        mapping: dict[str, str],
        rows: tuple[dict[str, str], ...],
        detector_version: str,
        report: dict[str, object],
    ) -> bool: ...

    def approve_privacy(
        self, *, workspace_id: UUID, dataset_id: UUID, approver_user_id: str
    ) -> PrivacyApprovalRecord | None: ...

    def mark_raw_deleted(
        self, *, workspace_id: UUID, dataset_id: UUID, reason: str, actor_user_id: str
    ) -> datetime | None: ...

    def mark_privacy_failed(
        self, *, workspace_id: UUID, dataset_id: UUID, failure_code: str
    ) -> bool: ...

    def request_deletion(self, *, workspace_id: UUID, dataset_id: UUID) -> None: ...

    def delete_dataset(
        self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str
    ) -> DatasetDeletionRecord | None: ...

    def close(self) -> None: ...


class PostgresDatasetRepository:
    """Persist dataset state with explicit workspace predicates plus RLS."""

    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-datasets",
                open=False,
            ),
        )
        self._open_lock = Lock()
        self._opened = False

    def _ensure_open(self) -> None:
        if self._opened:
            return
        with self._open_lock:
            if not self._opened:
                self._pool.open()
                self._opened = True

    def create_upload(
        self,
        *,
        dataset_id: UUID,
        workspace_id: UUID,
        name: str,
        raw_object_key: str,
        declared_size_bytes: int,
        content_type: str,
        raw_delete_due_at: datetime,
        actor_user_id: str,
    ) -> UploadDataset:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                INSERT INTO application.datasets (
                  id,
                  workspace_id,
                  name,
                  source_type,
                  raw_object_key,
                  declared_size_bytes,
                  content_type,
                  raw_delete_due_at,
                  privacy_status,
                  validation_status
                )
                VALUES (%s, %s, %s, 'upload', %s, %s, %s, %s, 'pending', 'pending')
                ON CONFLICT (id) DO NOTHING
                RETURNING
                  id,
                  workspace_id,
                  name,
                  raw_object_key,
                  declared_size_bytes,
                  content_type,
                  raw_delete_due_at,
                  validation_status,
                  content_hash,
                  mapping_json,
                  privacy_status,
                  redaction_version,
                  privacy_scan_mapping_hash,
                  raw_deleted_at,
                  retention_delete_due_at
                """,
                (
                    dataset_id,
                    workspace_id,
                    name,
                    raw_object_key,
                    declared_size_bytes,
                    content_type,
                    raw_delete_due_at,
                ),
            ).fetchone()
            created = row is not None
            if row is None:
                row = connection.execute(
                    """
                    SELECT
                      id,
                      workspace_id,
                      name,
                      raw_object_key,
                      declared_size_bytes,
                      content_type,
                      raw_delete_due_at,
                      validation_status,
                      content_hash,
                      mapping_json,
                      privacy_status,
                      redaction_version,
                      privacy_scan_mapping_hash,
                      raw_deleted_at,
                      retention_delete_due_at
                    FROM application.datasets
                    WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                    """,
                    (workspace_id, dataset_id),
                ).fetchone()
            if created:
                connection.execute(
                    """
                    INSERT INTO application.audit_events (
                      id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
                    )
                    VALUES (%s, %s, %s, %s, 'upload.created', %s)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (
                        uuid5(NAMESPACE_URL, f"resolvelab:{dataset_id}:upload-created"),
                        workspace_id,
                        dataset_id,
                        actor_user_id,
                        Jsonb(
                            {
                                "content_type": content_type,
                                "declared_size_bytes": declared_size_bytes,
                                "raw_delete_due_at": raw_delete_due_at.isoformat(),
                            }
                        ),
                    ),
                )
        if row is None:
            raise RuntimeError("Upload creation did not return a record")
        upload = _upload_from_row(row)
        if (
            upload.workspace_id != workspace_id
            or upload.name != name
            or upload.raw_object_key != raw_object_key
            or upload.declared_size_bytes != declared_size_bytes
            or upload.content_type != content_type
        ):
            raise ValueError("Idempotency key was already used for a different upload request")
        return upload

    def get_upload(self, workspace_id: UUID, dataset_id: UUID) -> UploadDataset | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT
                  id,
                  workspace_id,
                  name,
                  raw_object_key,
                  declared_size_bytes,
                  content_type,
                  raw_delete_due_at,
                  validation_status,
                  content_hash,
                  mapping_json,
                  privacy_status,
                  redaction_version,
                  privacy_scan_mapping_hash,
                  raw_deleted_at,
                  retention_delete_due_at
                FROM application.datasets
                WHERE workspace_id = %s
                  AND id = %s
                  AND source_type = 'upload'
                  AND deleted_at IS NULL
                """,
                (workspace_id, dataset_id),
            ).fetchone()
        return None if row is None else _upload_from_row(row)

    def save_validation(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        observed_size_bytes: int,
        content_hash: str,
        row_count: int,
        column_count: int,
        mapping: dict[str, str],
        report: dict[str, object],
        validation_status: str,
    ) -> bool:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            current = connection.execute(
                """
                SELECT content_hash, mapping_json
                FROM application.datasets
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                FOR UPDATE
                """,
                (workspace_id, dataset_id),
            ).fetchone()
            if current is None:
                return False
            invalidates_privacy = (
                current["content_hash"] != content_hash
                or current["mapping_json"] != mapping
                or validation_status != "valid"
            )
            result = connection.execute(
                """
                UPDATE application.datasets
                SET observed_size_bytes = %s,
                    content_hash = %s,
                    row_count = %s,
                    column_count = %s,
                    schema_version = '1.0.0',
                    mapping_json = %s,
                    validation_report_json = %s,
                    validation_status = %s,
                    privacy_status = CASE WHEN %s THEN 'pending' ELSE privacy_status END,
                    redaction_version = CASE WHEN %s THEN NULL ELSE redaction_version END,
                    privacy_report_json = CASE WHEN %s THEN NULL ELSE privacy_report_json END,
                    privacy_scanned_at = CASE WHEN %s THEN NULL ELSE privacy_scanned_at END,
                    privacy_scan_mapping_hash = CASE
                      WHEN %s THEN NULL ELSE privacy_scan_mapping_hash
                    END,
                    privacy_approved_at = CASE WHEN %s THEN NULL ELSE privacy_approved_at END,
                    privacy_approved_by = CASE WHEN %s THEN NULL ELSE privacy_approved_by END,
                    privacy_approved_dataset_hash = CASE
                      WHEN %s THEN NULL ELSE privacy_approved_dataset_hash
                    END,
                    privacy_approved_mapping_hash = CASE
                      WHEN %s THEN NULL ELSE privacy_approved_mapping_hash
                    END
                WHERE workspace_id = %s
                  AND id = %s
                  AND source_type = 'upload'
                  AND deleted_at IS NULL
                """,
                (
                    observed_size_bytes,
                    content_hash,
                    row_count,
                    column_count,
                    Jsonb(mapping),
                    Jsonb(report),
                    validation_status,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    invalidates_privacy,
                    workspace_id,
                    dataset_id,
                ),
            )
            if invalidates_privacy:
                connection.execute(
                    "DELETE FROM application.category_analyses "
                    "WHERE workspace_id = %s AND dataset_id = %s",
                    (workspace_id, dataset_id),
                )
                connection.execute(
                    "DELETE FROM application.embedding_cache "
                    "WHERE workspace_id = %s AND dataset_id = %s",
                    (workspace_id, dataset_id),
                )
                connection.execute(
                    "DELETE FROM application.tickets WHERE workspace_id = %s AND dataset_id = %s",
                    (workspace_id, dataset_id),
                )
        return result.rowcount == 1

    def save_privacy_scan(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        mapping: dict[str, str],
        rows: tuple[dict[str, str], ...],
        detector_version: str,
        report: dict[str, object],
    ) -> bool:
        self._ensure_open()
        body_header = mapping["body"]
        ticket_id_header = mapping.get("ticket_id")
        subject_header = mapping.get("subject")
        reply_header = mapping.get("agent_reply")
        resolution_header = mapping.get("resolution_text")
        resolution_minutes_header = mapping.get("resolution_minutes")
        knowledge_refs_header = mapping.get("knowledge_refs")
        category_header = mapping.get("category")
        canonical_headers = set(mapping.values())
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            updated = connection.execute(
                """
                UPDATE application.datasets
                SET privacy_status = 'awaiting_approval',
                    redaction_version = %s,
                    privacy_report_json = %s,
                    privacy_scanned_at = now(),
                    privacy_scan_mapping_hash = %s,
                    retention_delete_due_at = now() + interval '7 days',
                    privacy_approved_at = NULL,
                    privacy_approved_by = NULL,
                    privacy_approved_dataset_hash = NULL,
                    privacy_approved_mapping_hash = NULL
                WHERE workspace_id = %s
                  AND id = %s
                  AND validation_status = 'valid'
                  AND deleted_at IS NULL
                """,
                (
                    detector_version,
                    Jsonb(report),
                    _mapping_hash(mapping),
                    workspace_id,
                    dataset_id,
                ),
            )
            if updated.rowcount != 1:
                return False
            # The new scan moves the deadline, so answers to the old text can't stay.
            connection.execute(
                "UPDATE application.model_calls SET result_json = NULL "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.category_analyses "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.embedding_cache "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.tickets WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.tickets (
                      id,
                      workspace_id,
                      dataset_id,
                      source_ticket_id,
                      subject,
                      body,
                      agent_reply,
                      resolution_text,
                      resolution_minutes,
                      knowledge_refs_json,
                      historical_category,
                      metadata_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        (
                            _ticket_id(dataset_id, row_number),
                            workspace_id,
                            dataset_id,
                            row.get(ticket_id_header) if ticket_id_header else None,
                            row.get(subject_header) if subject_header else None,
                            row[body_header],
                            row.get(reply_header) if reply_header else None,
                            row.get(resolution_header) if resolution_header else None,
                            _optional_nonnegative_float(
                                row.get(resolution_minutes_header)
                                if resolution_minutes_header
                                else None
                            ),
                            Jsonb(
                                _knowledge_refs(
                                    row.get(knowledge_refs_header)
                                    if knowledge_refs_header
                                    else None
                                )
                            ),
                            row.get(category_header) if category_header else None,
                            Jsonb(
                                {
                                    header: value
                                    for header, value in row.items()
                                    if header not in canonical_headers
                                }
                            ),
                        )
                        for row_number, row in enumerate(rows, start=1)
                    ),
                )
        return True

    def approve_privacy(
        self, *, workspace_id: UUID, dataset_id: UUID, approver_user_id: str
    ) -> PrivacyApprovalRecord | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT
                  content_hash,
                  mapping_json,
                  privacy_status,
                  redaction_version,
                  privacy_scan_mapping_hash
                FROM application.datasets
                WHERE workspace_id = %s
                  AND id = %s
                  AND validation_status = 'valid'
                  AND raw_deleted_at IS NOT NULL
                  AND deleted_at IS NULL
                FOR UPDATE
                """,
                (workspace_id, dataset_id),
            ).fetchone()
            if (
                row is None
                or row["privacy_status"] != "awaiting_approval"
                or row["content_hash"] is None
                or row["redaction_version"] is None
                or row["privacy_scan_mapping_hash"] != _mapping_hash(row["mapping_json"])
            ):
                return None
            approved = connection.execute(
                """
                UPDATE application.datasets
                SET privacy_status = 'approved',
                    privacy_approved_at = now(),
                    privacy_approved_by = %s,
                    privacy_approved_dataset_hash = content_hash,
                    privacy_approved_mapping_hash = privacy_scan_mapping_hash
                WHERE workspace_id = %s AND id = %s
                RETURNING
                  privacy_approved_at,
                  privacy_approved_dataset_hash,
                  privacy_approved_mapping_hash,
                  redaction_version
                """,
                (approver_user_id, workspace_id, dataset_id),
            ).fetchone()
            if approved is None:
                return None
            event_id = uuid5(
                NAMESPACE_URL,
                f"resolvelab:{dataset_id}:privacy-approved:{approved['privacy_approved_at'].isoformat()}",
            )
            connection.execute(
                """
                INSERT INTO application.audit_events (
                  id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
                )
                VALUES (%s, %s, %s, %s, 'privacy.approved', %s)
                """,
                (
                    event_id,
                    workspace_id,
                    dataset_id,
                    approver_user_id,
                    Jsonb(
                        {
                            "dataset_hash": approved["privacy_approved_dataset_hash"],
                            "mapping_hash": approved["privacy_approved_mapping_hash"],
                            "redaction_version": approved["redaction_version"],
                        }
                    ),
                ),
            )
        return PrivacyApprovalRecord(
            dataset_id=dataset_id,
            approved_at=cast(datetime, approved["privacy_approved_at"]),
            approver_user_id=approver_user_id,
            dataset_hash=str(approved["privacy_approved_dataset_hash"]),
            mapping_hash=str(approved["privacy_approved_mapping_hash"]),
            redaction_version=str(approved["redaction_version"]),
        )

    def mark_raw_deleted(
        self, *, workspace_id: UUID, dataset_id: UUID, reason: str, actor_user_id: str
    ) -> datetime | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                UPDATE application.datasets
                SET raw_deleted_at = COALESCE(raw_deleted_at, now()),
                    deletion_last_error_code = NULL
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                RETURNING raw_deleted_at
                """,
                (workspace_id, dataset_id),
            ).fetchone()
            if row is None:
                return None
            deleted_at = cast(datetime, row["raw_deleted_at"])
            event_id = uuid5(NAMESPACE_URL, f"resolvelab:{dataset_id}:raw-deleted:{reason}")
            connection.execute(
                """
                INSERT INTO application.audit_events (
                  id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
                )
                VALUES (%s, %s, %s, %s, 'raw.deleted', %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    event_id,
                    workspace_id,
                    dataset_id,
                    actor_user_id,
                    Jsonb({"reason": reason, "status": "complete"}),
                ),
            )
        return deleted_at

    def mark_privacy_failed(
        self, *, workspace_id: UUID, dataset_id: UUID, failure_code: str
    ) -> bool:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            # Locked first, so a scan or analysis still being saved ends, then is deleted too.
            connection.execute(
                "SELECT 1 FROM application.datasets WHERE workspace_id = %s AND id = %s FOR UPDATE",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.category_analyses "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.embedding_cache "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.tickets WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            result = connection.execute(
                """
                UPDATE application.datasets
                SET privacy_status = 'rejected',
                    privacy_report_json = NULL,
                    deletion_last_error_code = %s
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (failure_code, workspace_id, dataset_id),
            )
        return result.rowcount == 1

    def request_deletion(self, *, workspace_id: UUID, dataset_id: UUID) -> None:
        """Object storage is down. Make everything due now, so the retention sweeper finishes it."""
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            connection.execute(
                """
                UPDATE application.datasets
                SET deletion_requested_at = COALESCE(deletion_requested_at, now()),
                    raw_delete_due_at = LEAST(raw_delete_due_at, now()),
                    retention_delete_due_at = LEAST(retention_delete_due_at, now())
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                """,
                (workspace_id, dataset_id),
            )

    def delete_dataset(
        self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str
    ) -> DatasetDeletionRecord | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            # Locked first, so a scan or analysis still being saved ends, then is deleted too.
            connection.execute(
                "SELECT 1 FROM application.datasets WHERE workspace_id = %s AND id = %s FOR UPDATE",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.category_analyses "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.embedding_cache "
                "WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            connection.execute(
                "DELETE FROM application.tickets WHERE workspace_id = %s AND dataset_id = %s",
                (workspace_id, dataset_id),
            )
            row = connection.execute(
                """
                UPDATE application.datasets
                SET name = 'Deleted dataset',
                    deleted_at = now(),
                    deletion_requested_at = COALESCE(deletion_requested_at, now()),
                    deletion_completed_at = now(),
                    raw_deleted_at = COALESCE(raw_deleted_at, now()),
                    privacy_status = 'deleted',
                    validation_status = 'pending',
                    content_hash = NULL,
                    row_count = NULL,
                    column_count = NULL,
                    mapping_json = '{}'::jsonb,
                    validation_report_json = NULL,
                    privacy_report_json = NULL,
                    privacy_approved_at = NULL,
                    privacy_approved_by = NULL,
                    privacy_approved_dataset_hash = NULL,
                    privacy_approved_mapping_hash = NULL,
                    ai_consent_version = NULL,
                    ai_consent_at = NULL,
                    ai_consent_by = NULL,
                    deletion_last_error_code = NULL
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                RETURNING deletion_completed_at
                """,
                (workspace_id, dataset_id),
            ).fetchone()
            if row is None:
                return None
            completed_at = cast(datetime, row["deletion_completed_at"])
            event_id = uuid5(NAMESPACE_URL, f"resolvelab:{dataset_id}:dataset-deleted")
            connection.execute(
                """
                INSERT INTO application.audit_events (
                  id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
                )
                VALUES (%s, %s, %s, %s, 'dataset.deleted', %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    event_id,
                    workspace_id,
                    dataset_id,
                    actor_user_id,
                    Jsonb({"status": "complete", "scope": "primary_storage"}),
                ),
            )
        return DatasetDeletionRecord(
            dataset_id=dataset_id,
            completed_at=completed_at,
            raw_object_deleted=True,
        )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()


def _upload_from_row(row: dict[str, Any]) -> UploadDataset:
    return UploadDataset(
        dataset_id=UUID(str(row["id"])),
        workspace_id=UUID(str(row["workspace_id"])),
        name=str(row["name"]),
        raw_object_key=str(row["raw_object_key"]),
        declared_size_bytes=int(row["declared_size_bytes"]),
        content_type=str(row["content_type"]),
        raw_delete_due_at=cast(datetime, row["raw_delete_due_at"]),
        validation_status=str(row["validation_status"]),
        content_hash=(None if row["content_hash"] is None else str(row["content_hash"])),
        mapping=cast(dict[str, str], row["mapping_json"]),
        privacy_status=str(row["privacy_status"]),
        redaction_version=(
            None if row["redaction_version"] is None else str(row["redaction_version"])
        ),
        privacy_scan_mapping_hash=(
            None
            if row["privacy_scan_mapping_hash"] is None
            else str(row["privacy_scan_mapping_hash"])
        ),
        raw_deleted_at=cast(datetime | None, row["raw_deleted_at"]),
        retention_delete_due_at=cast(datetime | None, row["retention_delete_due_at"]),
    )


def _ticket_id(dataset_id: UUID, row_number: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"resolvelab:{dataset_id}:redacted-row:{row_number}")


def _mapping_hash(mapping: dict[str, str]) -> str:
    payload = json.dumps(mapping, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def _optional_nonnegative_float(value: str | None) -> float | None:
    if value is None or not value.strip():
        return None
    parsed = float(value)
    return parsed if parsed >= 0 else None


def _knowledge_refs(value: str | None) -> list[str]:
    if value is None or not value.strip():
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        parsed = [item.strip() for item in value.split(",")]
    if not isinstance(parsed, list):
        return []
    return [str(item).strip() for item in parsed if str(item).strip()][:50]
