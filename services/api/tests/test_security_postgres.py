"""PostgreSQL audit-boundary integration coverage."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest
from psycopg.errors import CheckViolation
from psycopg.types.json import Jsonb
from resolvelab_api.datasets import PostgresDatasetRepository

DATABASE_URL = os.getenv(
    "RESOLVELAB_TEST_DATABASE_URL",
    "postgresql://resolvelab:resolvelab-local-only@localhost:5432/resolvelab",
)


@pytest.mark.integration
def test_upload_audit_event_is_idempotent_bounded_and_rejects_private_fields() -> None:
    suffix = uuid4().hex
    user_id = f"wp71-{suffix}"
    workspace_id = uuid4()
    dataset_id = uuid4()
    repository = PostgresDatasetRepository(DATABASE_URL)
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute(
            """
            INSERT INTO auth."user" (
              "id", "name", "email", "emailVerified", "createdAt", "updatedAt"
            )
            VALUES (%s, 'WP-7.1 integration', %s, true, now(), now())
            """,
            (user_id, f"{suffix}@example.test"),
        )
        connection.execute(
            "INSERT INTO application.workspaces (id, name, owner_user_id) VALUES (%s, %s, %s)",
            (workspace_id, "WP-7.1 integration", user_id),
        )

    deadline = datetime.now(UTC) + timedelta(hours=24)
    try:
        for _ in range(2):
            repository.create_upload(
                dataset_id=dataset_id,
                workspace_id=workspace_id,
                name="Synthetic audit fixture",
                raw_object_key=f"raw/{workspace_id}/{dataset_id}.csv",
                declared_size_bytes=1_024,
                content_type="text/csv",
                raw_delete_due_at=deadline,
                actor_user_id=user_id,
            )

        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute(
                "SELECT set_config('resolvelab.workspace_id', %s, false)",
                (str(workspace_id),),
            )
            events = connection.execute(
                """
                SELECT event_type, actor_user_id, evidence_json
                FROM application.audit_events
                WHERE workspace_id = %s AND dataset_id = %s
                """,
                (workspace_id, dataset_id),
            ).fetchall()

            assert len(events) == 1
            assert events[0][0:2] == ("upload.created", user_id)
            assert set(events[0][2]) == {
                "content_type",
                "declared_size_bytes",
                "raw_delete_due_at",
            }

            with pytest.raises(CheckViolation):
                connection.execute(
                    """
                    INSERT INTO application.audit_events (
                      id, workspace_id, dataset_id, actor_user_id, event_type, evidence_json
                    )
                    VALUES (%s, %s, %s, %s, 'security.invalid_fixture', %s)
                    """,
                    (
                        uuid4(),
                        workspace_id,
                        dataset_id,
                        user_id,
                        Jsonb({"ticket_text": "synthetic private marker"}),
                    ),
                )
    finally:
        repository.close()
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))
