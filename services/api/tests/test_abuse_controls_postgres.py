"""PostgreSQL concurrent-run admission coverage."""

import os
from uuid import uuid4

import psycopg
import pytest
from psycopg.errors import RaiseException

DATABASE_URL = os.getenv(
    "RESOLVELAB_TEST_DATABASE_URL",
    "postgresql://resolvelab:resolvelab-local-only@localhost:5432/resolvelab",
)


@pytest.mark.integration
def test_workspace_concurrent_run_cap_rejects_and_recovers_after_completion() -> None:
    suffix = uuid4().hex
    user_id = f"wp72-{suffix}"
    workspace_id = uuid4()
    dataset_id = uuid4()
    first_run_id = uuid4()
    second_run_id = uuid4()
    third_run_id = uuid4()

    try:
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute(
                """
                INSERT INTO auth."user" (
                  "id", "name", "email", "emailVerified", "createdAt", "updatedAt"
                )
                VALUES (%s, 'WP-7.2 integration', %s, true, now(), now())
                """,
                (user_id, f"{suffix}@example.test"),
            )
            connection.execute(
                "INSERT INTO application.workspaces (id, name, owner_user_id) VALUES (%s, %s, %s)",
                (workspace_id, "WP-7.2 integration", user_id),
            )
            connection.execute(
                "SELECT set_config('resolvelab.workspace_id', %s, false)",
                (str(workspace_id),),
            )
            connection.execute(
                """
                INSERT INTO application.datasets (id, workspace_id, name, source_type)
                VALUES (%s, %s, 'Synthetic integration dataset', 'synthetic')
                """,
                (dataset_id, workspace_id),
            )
            connection.execute(
                """
                INSERT INTO application.workspace_quota_policies (
                  workspace_id, maximum_concurrent_runs
                )
                VALUES (%s, 2)
                """,
                (workspace_id,),
            )
            with pytest.raises(RaiseException, match="workspace_concurrent_run_limit_exceeded"):
                connection.execute(
                    """
                    INSERT INTO application.evaluation_runs (
                      id, workspace_id, dataset_id, status
                    )
                    VALUES
                      (%s, %s, %s, 'queued'),
                      (%s, %s, %s, 'running'),
                      (%s, %s, %s, 'queued')
                    """,
                    (
                        first_run_id,
                        workspace_id,
                        dataset_id,
                        second_run_id,
                        workspace_id,
                        dataset_id,
                        third_run_id,
                        workspace_id,
                        dataset_id,
                    ),
                )
            connection.execute(
                """
                INSERT INTO application.evaluation_runs (
                  id, workspace_id, dataset_id, status
                )
                VALUES (%s, %s, %s, 'queued'), (%s, %s, %s, 'running')
                """,
                (
                    first_run_id,
                    workspace_id,
                    dataset_id,
                    second_run_id,
                    workspace_id,
                    dataset_id,
                ),
            )

            with pytest.raises(RaiseException, match="workspace_concurrent_run_limit_exceeded"):
                connection.execute(
                    """
                    INSERT INTO application.evaluation_runs (
                      id, workspace_id, dataset_id, status
                    )
                    VALUES (%s, %s, %s, 'queued')
                    """,
                    (third_run_id, workspace_id, dataset_id),
                )

            connection.execute(
                "UPDATE application.evaluation_runs SET status = 'succeeded' WHERE id = %s",
                (first_run_id,),
            )
            connection.execute(
                """
                INSERT INTO application.evaluation_runs (
                  id, workspace_id, dataset_id, status
                )
                VALUES (%s, %s, %s, 'queued')
                """,
                (third_run_id, workspace_id, dataset_id),
            )
    finally:
        with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))
