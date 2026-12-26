"""Per-dataset permission to send redacted text to Anthropic, and the words people agree to."""

from __future__ import annotations

import hashlib
from datetime import datetime
from threading import Lock
from typing import Annotated, Any, Literal, NamedTuple, Protocol, cast
from uuid import UUID, uuid4

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field

CONSENT_LABEL = (
    "Yes, send redacted text from this dataset to Anthropic so its Claude AI can write draft "
    "replies."
)
# The retention and training statements were read on 2026-12-25 from
# https://support.claude.com/en/articles/15425695-covered-models
# https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data
# https://www.anthropic.com/legal/commercial-terms
CONSENT_STATEMENTS = (
    "What is sent: for each draft, the redacted subject and body of one ticket. With it go up to "
    "20 pieces of evidence from the same dataset: redacted resolutions or agent replies from other "
    "tickets, and knowledge references. The ticket and each piece carry an internal ID. Your file, "
    "its name and your email address are not sent.",
    "Why: so Claude can write a draft for you to check.",
    "How long Anthropic keeps it: at least 30 days, then it is deleted automatically. Text that "
    "its systems flag for breaking its usage policy can be kept for up to 2 years, and the law can "
    "require longer. Its commercial terms say it may not train models on what we send.",
    "Automatic redaction can miss personal details, so check the redacted preview first.",
    "This is your choice. Without it, nothing goes to Anthropic and ReplyGauge uses its built-in "
    "check, which never writes a draft. You can withdraw at any time. That stops new requests. A "
    "request that has already started may still finish, and neither withdrawing nor deleting the "
    "dataset can take back text already sent.",
)
# Part of the version comes from the words, so changing them always asks everyone again.
CONSENT_VERSION = (
    "2026-12-25."
    + hashlib.sha256("\n".join((CONSENT_LABEL, *CONSENT_STATEMENTS)).encode()).hexdigest()[:12]
)


class StrictConsentModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AiConsentRequest(StrictConsentModel):
    agree: Literal[True]
    wording_version: Annotated[str, Field(min_length=1, max_length=80)]
    # Which redaction approval the person was looking at.
    approved_at: datetime


class AiConsentResponse(StrictConsentModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    # False while this installation has Claude switched off. Nothing is asked for then.
    available: bool
    granted: bool
    granted_at: datetime | None
    approved_at: datetime | None
    wording_version: str = CONSENT_VERSION
    label: str = CONSENT_LABEL
    statements: tuple[str, ...] = CONSENT_STATEMENTS


class ConsentedDataset(StrictConsentModel):
    dataset_id: UUID
    name: str
    uploaded_at: datetime
    agreed_at: datetime


class ConsentState(NamedTuple):
    approved_at: datetime | None
    granted_at: datetime | None


class AiConsentRepository(Protocol):
    def state(self, workspace_id: UUID, dataset_id: UUID) -> ConsentState: ...

    def consented(self, workspace_id: UUID) -> tuple[ConsentedDataset, ...]: ...

    def grant(
        self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str, approved_at: datetime
    ) -> bool: ...

    def withdraw(self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str) -> None: ...

    def close(self) -> None: ...


class PostgresAiConsentRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-ai-consent",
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

    def state(self, workspace_id: UUID, dataset_id: UUID) -> ConsentState:
        """Consent that counts now. Old wording, an older redaction, or an expired dataset don't."""
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT privacy_approved_at,
                       CASE WHEN ai_consent_version = %s AND ai_consent_at >= privacy_approved_at
                         THEN ai_consent_at END AS granted_at
                FROM application.datasets
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                  AND privacy_status = 'approved' AND retention_delete_due_at > now()
                """,
                (CONSENT_VERSION, workspace_id, dataset_id),
            ).fetchone()
        if row is None:
            return ConsentState(approved_at=None, granted_at=None)
        return ConsentState(approved_at=row["privacy_approved_at"], granted_at=row["granted_at"])

    def consented(self, workspace_id: UUID) -> tuple[ConsentedDataset, ...]:
        """Every dataset with a yes on record, so its owner can find it again and withdraw."""
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            rows = connection.execute(
                """
                SELECT id, name, created_at, ai_consent_at FROM application.datasets
                WHERE workspace_id = %s AND deleted_at IS NULL AND ai_consent_version = %s
                  AND ai_consent_at >= privacy_approved_at AND privacy_status = 'approved'
                  AND retention_delete_due_at > now()
                ORDER BY ai_consent_at DESC
                """,
                (workspace_id, CONSENT_VERSION),
            ).fetchall()
        return tuple(
            ConsentedDataset(
                dataset_id=row["id"],
                name=row["name"],
                uploaded_at=row["created_at"],
                agreed_at=row["ai_consent_at"],
            )
            for row in rows
        )

    def grant(
        self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str, approved_at: datetime
    ) -> bool:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                UPDATE application.datasets
                SET ai_consent_version = %s, ai_consent_at = now(), ai_consent_by = %s
                WHERE workspace_id = %s AND id = %s AND deleted_at IS NULL
                  AND privacy_status = 'approved' AND privacy_approved_at = %s
                  AND retention_delete_due_at > now()
                RETURNING id
                """,
                (CONSENT_VERSION, actor_user_id, workspace_id, dataset_id, approved_at),
            ).fetchone()
            if row is None:
                return False
            self._record(
                connection,
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                actor_user_id=actor_user_id,
                event_type="ai_consent.granted",
                wording_version=CONSENT_VERSION,
            )
        return True

    def withdraw(self, *, workspace_id: UUID, dataset_id: UUID, actor_user_id: str) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT ai_consent_version FROM application.datasets
                WHERE workspace_id = %s AND id = %s AND ai_consent_version IS NOT NULL
                FOR UPDATE
                """,
                (workspace_id, dataset_id),
            ).fetchone()
            if row is None:
                return
            connection.execute(
                """
                UPDATE application.datasets
                SET ai_consent_version = NULL, ai_consent_at = NULL, ai_consent_by = NULL
                WHERE workspace_id = %s AND id = %s
                """,
                (workspace_id, dataset_id),
            )
            self._record(
                connection,
                workspace_id=workspace_id,
                dataset_id=dataset_id,
                actor_user_id=actor_user_id,
                event_type="ai_consent.withdrawn",
                wording_version=str(row["ai_consent_version"]),
            )

    @staticmethod
    def _record(
        connection: Connection[dict[str, Any]],
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        actor_user_id: str,
        event_type: str,
        wording_version: str,
    ) -> None:
        connection.execute(
            """
            INSERT INTO application.audit_events (
              id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                uuid4(),
                workspace_id,
                dataset_id,
                actor_user_id,
                event_type,
                Jsonb({"provider": "anthropic", "wording_version": wording_version}),
            ),
        )

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()
