"""Train-only evidence retrieval and deterministic citation verification."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from threading import Lock
from typing import Annotated, Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

RETRIEVAL_VERSION = "lexical-train-evidence-v1"
ClaimStatus = Literal["supported", "unsupported", "invalid_evidence", "proposed_clarification"]

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "for",
        "from",
        "has",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "will",
        "with",
    }
)


class StrictEvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)


@dataclass(frozen=True, slots=True)
class EvidenceQuery:
    ticket_id: UUID
    redacted_text: str


@dataclass(frozen=True, slots=True)
class EvidenceSource:
    source_type: Literal["redacted_ticket", "knowledge_item"]
    source_id_hash: str
    redacted_content: str


class EvidenceRetrievalRequest(StrictEvidenceModel):
    category_id: UUID
    ticket_id: UUID
    limit: Annotated[int, Field(ge=1, le=20)] = 8


class EvidenceItemResponse(StrictEvidenceModel):
    evidence_id: Annotated[str, StringConstraints(pattern=r"^ev_[a-f0-9]{32}$")]
    source_type: Literal["redacted_ticket", "knowledge_item"]
    source_id: Annotated[str, StringConstraints(pattern=r"^src_[a-f0-9]{16}$")]
    redacted_excerpt: Annotated[str, StringConstraints(max_length=1_000)]
    content_hash: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    relevance_score: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    rank: Annotated[int, Field(ge=1)]


class EvidencePackResponse(StrictEvidenceModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    evidence_pack_id: UUID
    dataset_id: UUID
    category_id: UUID
    query_ticket_id: UUID
    retrieval_version: Literal["lexical-train-evidence-v1"] = "lexical-train-evidence-v1"
    items: tuple[EvidenceItemResponse, ...]
    methodology_note: str = (
        "The query is held out. Retrievable historical resolutions and knowledge references come "
        "only from train tickets in the same discovered category."
    )


class DraftClaim(StrictEvidenceModel):
    claim_id: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    text: Annotated[str, StringConstraints(min_length=1, max_length=2_000)]
    evidence_ids: Annotated[list[str], Field(max_length=20)] = Field(default_factory=list)
    proposed_clarification: bool = False


class CitationVerificationRequest(StrictEvidenceModel):
    evidence_pack_id: UUID
    claims: Annotated[list[DraftClaim], Field(min_length=1, max_length=100)]


class ClaimVerification(StrictEvidenceModel):
    claim_id: str
    status: ClaimStatus
    evidence_ids: tuple[str, ...]
    invalid_evidence_ids: tuple[str, ...]
    lexical_support: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    explanation: str


class CitationVerificationResponse(StrictEvidenceModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    evidence_pack_id: UUID
    supported: bool
    claims: tuple[ClaimVerification, ...]
    unsupported_claim_ids: tuple[str, ...]
    invalid_evidence_ids: tuple[str, ...]


class EvidenceRepository(Protocol):
    def select_held_out_ticket(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> UUID | None: ...

    def load_retrieval_inputs(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        category_id: UUID,
        ticket_id: UUID,
    ) -> tuple[EvidenceQuery | None, tuple[EvidenceSource, ...]]: ...

    def get_pack(
        self, *, workspace_id: UUID, evidence_pack_id: UUID
    ) -> EvidencePackResponse | None: ...

    def save_pack(
        self,
        *,
        workspace_id: UUID,
        sources: Mapping[str, EvidenceSource],
        response: EvidencePackResponse,
    ) -> None: ...

    def load_active_evidence(
        self, *, workspace_id: UUID, dataset_id: UUID, evidence_pack_id: UUID
    ) -> Mapping[str, str] | None: ...

    def close(self) -> None: ...


class PostgresEvidenceRepository:
    def __init__(self, database_url: str) -> None:
        self._pool = cast(
            ConnectionPool[Connection[dict[str, Any]]],
            ConnectionPool(
                conninfo=database_url,
                kwargs={"autocommit": False, "row_factory": dict_row},
                min_size=0,
                max_size=5,
                name="resolvelab-api-evidence",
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

    def load_retrieval_inputs(
        self,
        *,
        workspace_id: UUID,
        dataset_id: UUID,
        category_id: UUID,
        ticket_id: UUID,
    ) -> tuple[EvidenceQuery | None, tuple[EvidenceSource, ...]]:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            query_row = connection.execute(
                """
                SELECT t.id, t.subject, t.body
                FROM application.tickets t
                JOIN application.datasets d ON d.id = t.dataset_id
                WHERE t.workspace_id = %s AND t.dataset_id = %s AND t.id = %s
                  AND t.discovered_category_id = %s AND t.split IN ('validation', 'test')
                  AND d.deleted_at IS NULL
                """,
                (workspace_id, dataset_id, ticket_id, category_id),
            ).fetchone()
            source_rows = connection.execute(
                """
                SELECT id, agent_reply, resolution_text, knowledge_refs_json
                FROM application.tickets
                WHERE workspace_id = %s AND dataset_id = %s
                  AND discovered_category_id = %s AND split = 'train'
                ORDER BY id
                """,
                (workspace_id, dataset_id, category_id),
            ).fetchall()
        if query_row is None:
            return None, ()
        query = EvidenceQuery(
            ticket_id=UUID(str(query_row["id"])),
            redacted_text="\n".join(
                value
                for value in (
                    "" if query_row["subject"] is None else str(query_row["subject"]),
                    str(query_row["body"]),
                )
                if value
            ),
        )
        sources: dict[tuple[str, str, str], EvidenceSource] = {}
        for row in source_rows:
            ticket_source_hash = hashlib.sha256(str(row["id"]).encode()).hexdigest()
            content = _bounded_text(str(row["resolution_text"] or "")) or _bounded_text(
                str(row["agent_reply"] or "")
            )
            if content:
                sources[("redacted_ticket", ticket_source_hash, content)] = EvidenceSource(
                    source_type="redacted_ticket",
                    source_id_hash=ticket_source_hash,
                    redacted_content=content,
                )
            for knowledge_ref in _string_tuple(row["knowledge_refs_json"]):
                reference_hash = hashlib.sha256(knowledge_ref.encode()).hexdigest()
                content = _bounded_text(f"Approved knowledge reference: {knowledge_ref}")
                sources[("knowledge_item", reference_hash, content)] = EvidenceSource(
                    source_type="knowledge_item",
                    source_id_hash=reference_hash,
                    redacted_content=content,
                )
        return query, tuple(sources[key] for key in sorted(sources))

    def select_held_out_ticket(
        self, *, workspace_id: UUID, dataset_id: UUID, category_id: UUID
    ) -> UUID | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT t.id
                FROM application.tickets t
                JOIN application.datasets d ON d.id = t.dataset_id
                WHERE t.workspace_id = %s AND t.dataset_id = %s
                  AND t.discovered_category_id = %s AND t.split IN ('validation', 'test')
                  AND d.deleted_at IS NULL
                ORDER BY CASE t.split WHEN 'validation' THEN 0 ELSE 1 END, t.id
                LIMIT 1
                """,
                (workspace_id, dataset_id, category_id),
            ).fetchone()
        return None if row is None else UUID(str(row["id"]))

    def get_pack(
        self, *, workspace_id: UUID, evidence_pack_id: UUID
    ) -> EvidencePackResponse | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            row = connection.execute(
                """
                SELECT p.result_json
                FROM application.evidence_packs p
                JOIN application.datasets d ON d.id = p.dataset_id
                WHERE p.workspace_id = %s AND p.id = %s AND d.deleted_at IS NULL
                """,
                (workspace_id, evidence_pack_id),
            ).fetchone()
        return None if row is None else EvidencePackResponse.model_validate(row["result_json"])

    def save_pack(
        self,
        *,
        workspace_id: UUID,
        sources: Mapping[str, EvidenceSource],
        response: EvidencePackResponse,
    ) -> None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.evidence_items (
                      id, workspace_id, dataset_id, category_id, source_type, source_id_hash,
                      content_hash, redacted_content
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (id) DO NOTHING
                    """,
                    (
                        (
                            item.evidence_id,
                            workspace_id,
                            response.dataset_id,
                            response.category_id,
                            item.source_type,
                            sources[item.evidence_id].source_id_hash,
                            item.content_hash,
                            sources[item.evidence_id].redacted_content,
                        )
                        for item in response.items
                    ),
                )
            connection.execute(
                """
                INSERT INTO application.evidence_packs (
                  id, workspace_id, dataset_id, category_id, query_ticket_id,
                  retrieval_version, result_json
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (id) DO NOTHING
                """,
                (
                    response.evidence_pack_id,
                    workspace_id,
                    response.dataset_id,
                    response.category_id,
                    response.query_ticket_id,
                    response.retrieval_version,
                    Jsonb(response.model_dump(mode="json")),
                ),
            )
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO application.evidence_pack_items (
                      workspace_id, evidence_pack_id, evidence_id, rank, relevance_score
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (evidence_pack_id, evidence_id) DO NOTHING
                    """,
                    (
                        (
                            workspace_id,
                            response.evidence_pack_id,
                            item.evidence_id,
                            item.rank,
                            item.relevance_score,
                        )
                        for item in response.items
                    ),
                )

    def load_active_evidence(
        self, *, workspace_id: UUID, dataset_id: UUID, evidence_pack_id: UUID
    ) -> Mapping[str, str] | None:
        self._ensure_open()
        with self._pool.connection() as connection, connection.transaction():
            self._set_workspace_context(connection, workspace_id)
            pack = connection.execute(
                """
                SELECT p.id
                FROM application.evidence_packs p
                JOIN application.datasets d ON d.id = p.dataset_id
                WHERE p.workspace_id = %s AND p.dataset_id = %s AND p.id = %s
                  AND d.deleted_at IS NULL
                """,
                (workspace_id, dataset_id, evidence_pack_id),
            ).fetchone()
            if pack is None:
                return None
            rows = connection.execute(
                """
                SELECT e.id, e.redacted_content
                FROM application.evidence_pack_items pi
                JOIN application.evidence_items e ON e.id = pi.evidence_id
                WHERE pi.workspace_id = %s AND pi.evidence_pack_id = %s
                  AND e.workspace_id = %s AND e.deleted_at IS NULL
                ORDER BY pi.rank
                """,
                (workspace_id, evidence_pack_id, workspace_id),
            ).fetchall()
        return {str(row["id"]): str(row["redacted_content"]) for row in rows}

    @staticmethod
    def _set_workspace_context(connection: Connection[dict[str, Any]], workspace_id: UUID) -> None:
        connection.execute(
            "SELECT set_config('resolvelab.workspace_id', %s, true)", (str(workspace_id),)
        )

    def close(self) -> None:
        if self._opened:
            self._pool.close()


def retrieve_evidence(
    *,
    dataset_id: UUID,
    category_id: UUID,
    query: EvidenceQuery,
    sources: tuple[EvidenceSource, ...],
    limit: int,
) -> tuple[EvidencePackResponse, dict[str, EvidenceSource]]:
    if not sources:
        raise ValueError("No train evidence is available for this category")
    identifiers = {_evidence_id(dataset_id, category_id, source): source for source in sources}
    scores = _lexical_scores(query.redacted_text, identifiers)
    ordered = sorted(
        identifiers,
        key=lambda evidence_id: (-scores[evidence_id], evidence_id),
    )[:limit]
    items = tuple(
        EvidenceItemResponse(
            evidence_id=evidence_id,
            source_type=identifiers[evidence_id].source_type,
            source_id=f"src_{identifiers[evidence_id].source_id_hash[:16]}",
            redacted_excerpt=_excerpt(identifiers[evidence_id].redacted_content),
            content_hash=_content_hash(identifiers[evidence_id].redacted_content),
            relevance_score=scores[evidence_id],
            rank=rank,
        )
        for rank, evidence_id in enumerate(ordered, start=1)
    )
    pack_identity = json.dumps(
        {
            "category_id": str(category_id),
            "dataset_id": str(dataset_id),
            "evidence_ids": ordered,
            "limit": limit,
            "query_hash": _content_hash(query.redacted_text),
            "query_ticket_id": str(query.ticket_id),
            "retrieval_version": RETRIEVAL_VERSION,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    response = EvidencePackResponse(
        evidence_pack_id=uuid5(NAMESPACE_URL, f"resolvelab:evidence-pack:{pack_identity}"),
        dataset_id=dataset_id,
        category_id=category_id,
        query_ticket_id=query.ticket_id,
        items=items,
    )
    return response, {item.evidence_id: identifiers[item.evidence_id] for item in items}


def verify_citations(
    *, evidence_pack_id: UUID, claims: list[DraftClaim], active_evidence: Mapping[str, str]
) -> CitationVerificationResponse:
    verifications: list[ClaimVerification] = []
    invalid_ids: set[str] = set()
    unsupported_ids: list[str] = []
    for claim in claims:
        cited = tuple(dict.fromkeys(claim.evidence_ids))
        invalid = tuple(sorted(set(cited) - set(active_evidence)))
        invalid_ids.update(invalid)
        if claim.proposed_clarification:
            status: ClaimStatus = "proposed_clarification"
            support = 1.0
            explanation = "Explicitly marked as a proposed clarification, not a factual claim."
        elif invalid:
            status = "invalid_evidence"
            support = 0.0
            explanation = "One or more citations are deleted or outside this evidence pack."
            unsupported_ids.append(claim.claim_id)
        elif not cited:
            status = "unsupported"
            support = 0.0
            explanation = "Factual claims require at least one evidence ID."
            unsupported_ids.append(claim.claim_id)
        else:
            support = _claim_support(claim.text, [active_evidence[item] for item in cited])
            status = "supported" if support >= 0.6 else "unsupported"
            explanation = (
                "Cited evidence passes the deterministic lexical support check."
                if status == "supported"
                else "Cited evidence does not support enough material claim terms."
            )
            if status == "unsupported":
                unsupported_ids.append(claim.claim_id)
        verifications.append(
            ClaimVerification(
                claim_id=claim.claim_id,
                status=status,
                evidence_ids=cited,
                invalid_evidence_ids=invalid,
                lexical_support=support,
                explanation=explanation,
            )
        )
    return CitationVerificationResponse(
        evidence_pack_id=evidence_pack_id,
        supported=not unsupported_ids and not invalid_ids,
        claims=tuple(verifications),
        unsupported_claim_ids=tuple(unsupported_ids),
        invalid_evidence_ids=tuple(sorted(invalid_ids)),
    )


def _evidence_id(dataset_id: UUID, category_id: UUID, source: EvidenceSource) -> str:
    identity = "|".join(
        (
            str(dataset_id),
            str(category_id),
            source.source_type,
            source.source_id_hash,
            _content_hash(source.redacted_content),
        )
    )
    return f"ev_{hashlib.sha256(identity.encode()).hexdigest()[:32]}"


def _lexical_scores(query: str, sources: Mapping[str, EvidenceSource]) -> dict[str, float]:
    query_terms = _tokens(query)
    documents = {key: _tokens(source.redacted_content) for key, source in sources.items()}
    document_frequency = Counter(term for terms in documents.values() for term in set(terms))
    count = len(documents)
    idf = {
        term: math.log((1 + count) / (1 + frequency)) + 1
        for term, frequency in document_frequency.items()
    }
    query_vector = _tfidf(query_terms, idf)
    return {
        key: round(_cosine(query_vector, _tfidf(terms, idf)), 6) for key, terms in documents.items()
    }


def _tfidf(terms: tuple[str, ...], idf: Mapping[str, float]) -> dict[str, float]:
    counts = Counter(terms)
    return {term: count * idf.get(term, 1.0) for term, count in counts.items()}


def _cosine(left: Mapping[str, float], right: Mapping[str, float]) -> float:
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if not left_norm or not right_norm:
        return 0.0
    shared = set(left) & set(right)
    return max(
        0.0, min(1.0, sum(left[key] * right[key] for key in shared) / left_norm / right_norm)
    )


def _claim_support(claim: str, evidence: list[str]) -> float:
    claim_terms = set(_tokens(claim))
    # A number or a word outside a-z must be in the evidence exactly. _tokens can't see either.
    if not claim_terms or _exact_terms(claim) - _exact_terms(" ".join(evidence)):
        return 0.0
    evidence_terms = set(_tokens(" ".join(evidence)))
    return round(len(claim_terms & evidence_terms) / len(claim_terms), 4)


def _exact_terms(value: str) -> set[str]:
    numbers = re.findall(r"(?<![\w.])-?\.?\d+(?:[.,:]\d+)*", value)
    words = re.findall(r"[^\W\d_]+", value.casefold())
    return {*numbers, *(word for word in words if not word.isascii())}


def _tokens(value: str) -> tuple[str, ...]:
    return tuple(
        token
        for token in re.findall(r"[a-z][a-z0-9-]+", value.casefold())
        if token not in _STOP_WORDS and len(token) > 1
    )


def _content_hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _excerpt(value: str) -> str:
    return value if len(value) <= 1_000 else f"{value[:999]}…"


def _bounded_text(value: str) -> str:
    normalised = " ".join(value.split())
    return normalised[:20_000]


def _string_tuple(value: object) -> tuple[str, ...]:
    if not isinstance(value, Sequence) or isinstance(value, str | bytes):
        return ()
    return tuple(str(item).strip() for item in value if isinstance(item, str) and item.strip())
