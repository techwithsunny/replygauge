"""Workspace-scoped persistence for upload lifecycle obligations."""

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
                  privacy_status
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
                      privacy_status
                    FROM application.datasets
                    WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                    """,
                    (workspace_id, dataset_id),
                ).fetchone()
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
                  privacy_status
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
                    validation_status = %s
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
                    workspace_id,
                    dataset_id,
                ),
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
        canonical_headers = set(mapping.values())
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            updated = connection.execute(
                """
                UPDATE application.datasets
                SET privacy_status = 'awaiting_approval',
                    redaction_version = %s,
                    privacy_report_json = %s,
                    privacy_scanned_at = now()
                WHERE workspace_id = %s
                  AND id = %s
                  AND validation_status = 'valid'
                  AND deleted_at IS NULL
                """,
                (detector_version, Jsonb(report), workspace_id, dataset_id),
            )
            if updated.rowcount != 1:
                return False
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
                      metadata_json
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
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
    )


def _ticket_id(dataset_id: UUID, row_number: int) -> UUID:
    return uuid5(NAMESPACE_URL, f"resolvelab:{dataset_id}:redacted-row:{row_number}")
