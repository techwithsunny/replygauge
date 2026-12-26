"""A synthetic approved dataset with one held-out ticket, for PostgreSQL tests."""

import os
from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg
from psycopg.types.json import Jsonb

DATABASE_URL = os.getenv(
    "RESOLVELAB_TEST_DATABASE_URL",
    "postgresql://resolvelab:resolvelab-local-only@localhost:5432/resolvelab",
)


@dataclass(frozen=True, slots=True)
class SeededDataset:
    user_id: str
    workspace_id: UUID
    dataset_id: UUID
    category_id: UUID
    generation_id: UUID
    query_id: UUID


def seed_draft_dataset(
    answers: tuple[tuple[str | None, str | None], ...],
    *,
    ticket_body: str = "Synthetic setup question",
) -> SeededDataset:
    """Each answer is the (resolution, agent reply) of one train ticket."""
    suffix = uuid4().hex
    user_id = f"draft-workflow-{suffix}"
    workspace_id, dataset_id, analysis_id, category_id, scoring_id, generation_id, query_id = (
        uuid4() for _ in range(7)
    )
    with psycopg.connect(DATABASE_URL) as connection:
        connection.execute(
            """
            INSERT INTO auth."user" (
              "id", "name", "email", "emailVerified", "createdAt", "updatedAt"
            ) VALUES (%s, 'Draft workflow', %s, true, now(), now())
            """,
            (user_id, f"{suffix}@example.test"),
        )
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, false)", (str(workspace_id),)
        )
        connection.execute(
            "INSERT INTO application.workspaces (id, name, owner_user_id) VALUES (%s, %s, %s)",
            (workspace_id, "Draft workflow", user_id),
        )
        connection.execute(
            """
            INSERT INTO application.datasets (
              id, workspace_id, name, source_type, raw_object_key, declared_size_bytes,
              content_type, content_hash, raw_delete_due_at, raw_deleted_at, validation_status,
              redaction_version, privacy_report_json, privacy_scanned_at,
              privacy_scan_mapping_hash, privacy_status, privacy_approved_at, privacy_approved_by,
              privacy_approved_dataset_hash, privacy_approved_mapping_hash, retention_delete_due_at
            ) VALUES (
              %(id)s, %(workspace_id)s, 'Synthetic draft fixture', 'upload', %(key)s, 1,
              'text/csv', %(hash)s, now(), now(), 'valid', 'synthetic-v1', '{}', now(),
              %(hash)s, 'approved', now(), %(user_id)s, %(hash)s, %(hash)s,
              now() + interval '7 days'
            )
            """,
            {
                "id": dataset_id,
                "workspace_id": workspace_id,
                "key": f"raw/{dataset_id}.csv",
                "hash": "a" * 64,
                "user_id": user_id,
            },
        )
        connection.execute(
            """
            INSERT INTO application.category_analyses (
              id, workspace_id, dataset_id, dataset_hash, split_seed, pipeline_version,
              embedding_version, naming_version, stability_score, result_json
            ) VALUES (%s, %s, %s, %s, 1, 'v1', 'v1', 'v1', 1, '{}')
            """,
            (analysis_id, workspace_id, dataset_id, "a" * 64),
        )
        connection.execute(
            """
            INSERT INTO application.categories (
              id, workspace_id, dataset_id, analysis_id, category_key, name, disposition,
              ticket_count, train_count, validation_count, test_count, stability_score
            ) VALUES (%s, %s, %s, %s, 'setup', 'Setup', 'stable', 3, 2, 0, 1, 1)
            """,
            (category_id, workspace_id, dataset_id, analysis_id),
        )
        for ticket_id, split, resolution, reply in (
            (query_id, "test", None, None),
            *((uuid4(), "train", *answer) for answer in answers),
        ):
            connection.execute(
                """
                INSERT INTO application.tickets (
                  id, workspace_id, dataset_id, body, resolution_text, agent_reply, split,
                  discovered_category_id
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    ticket_id,
                    workspace_id,
                    dataset_id,
                    ticket_body,
                    resolution,
                    reply,
                    split,
                    category_id,
                ),
            )
        connection.execute(
            """
            INSERT INTO application.opportunity_scoring_runs (
              id, workspace_id, dataset_id, analysis_id, scoring_version, result_json
            ) VALUES (%s, %s, %s, %s, 'v1', '{}')
            """,
            (scoring_id, workspace_id, dataset_id, analysis_id),
        )
        connection.execute(
            """
            INSERT INTO application.workflow_candidate_runs (
              id, workspace_id, dataset_id, scoring_id, generator_version, result_json
            ) VALUES (%s, %s, %s, %s, 'v1', %s)
            """,
            (generation_id, workspace_id, dataset_id, scoring_id, Jsonb({})),
        )
        connection.execute(
            """
            INSERT INTO application.opportunity_scores (
              id, workspace_id, dataset_id, scoring_id, category_id, rank, score, mandatory_review,
              component_scores_json
            ) VALUES (%s, %s, %s, %s, %s, 1, 1, false, '{}')
            """,
            (uuid4(), workspace_id, dataset_id, scoring_id, category_id),
        )
        connection.execute(
            """
            INSERT INTO application.workflow_candidates (
              id, workspace_id, dataset_id, run_id, category_id, version, treatment, candidate_json
            ) VALUES (%s, %s, %s, %s, %s, 'v1', 'draft_reply', %s)
            """,
            (
                uuid4(),
                workspace_id,
                dataset_id,
                generation_id,
                category_id,
                Jsonb(
                    {
                        "thresholds": {
                            "minimum_evidence_coverage": 0.1,
                            "minimum_confidence_score": 0.1,
                        }
                    }
                ),
            ),
        )
    return SeededDataset(
        user_id=user_id,
        workspace_id=workspace_id,
        dataset_id=dataset_id,
        category_id=category_id,
        generation_id=generation_id,
        query_id=query_id,
    )


def delete_seeded(user_id: str) -> None:
    with psycopg.connect(DATABASE_URL, autocommit=True) as connection:
        connection.execute('DELETE FROM auth."user" WHERE "id" = %s', (user_id,))
