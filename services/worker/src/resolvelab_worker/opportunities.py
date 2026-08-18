"""Versioned, train-only automation-opportunity scoring."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, replace
from importlib import resources
from statistics import median
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

SCORING_VERSION = "opportunity-scoring-v1"
MetricStatus = Literal["heuristic", "directional", "unavailable"]

_RISK_TERMS: dict[str, tuple[str, ...]] = {
    "security": ("security", "credential", "token", "breach", "compromised"),
    "billing_dispute": ("billing dispute", "chargeback", "unauthorised charge"),
    "refund": ("refund", "cancellation", "cancel subscription"),
    "legal": ("legal", "lawyer", "litigation", "regulator"),
    "safety": ("safety", "harm", "danger", "threat"),
    "account_ownership": ("account ownership", "workspace owner", "ownership transfer"),
    "identity": ("identity", "verification", "password", "sign in", "login", "access issue"),
    "sensitive_data": ("sensitive data", "personal data", "pii", "privacy request"),
}
_GENERIC_RESOLUTION_TERMS = frozenset(
    {"synthetic", "sample", "example", "demo", "reference", "ticket", "support"}
)


@dataclass(frozen=True, slots=True)
class ScoringConfig:
    version: str
    weights: dict[str, float]
    risk_penalty_weight: float
    mandatory_review_score_cap: float
    volume_full_score_share: float


@dataclass(frozen=True, slots=True)
class OpportunityCategory:
    category_id: UUID
    category_key: str
    name: str
    disposition: Literal["stable", "human_review"]
    train_count: int
    stability_score: float
    historical_labels: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OpportunityTicket:
    ticket_id: UUID
    category_id: UUID
    subject: str
    body: str
    agent_reply: str | None
    resolution_text: str | None
    resolution_minutes: float | None
    knowledge_refs: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ComponentScore:
    key: str
    label: str
    score: float
    weight: float
    status: MetricStatus
    formula: str
    sample_size: int


@dataclass(frozen=True, slots=True)
class ScoredOpportunity:
    opportunity_id: UUID
    category_id: UUID
    category_name: str
    rank: int
    score: float
    mandatory_review: bool
    risk_flags: tuple[str, ...]
    components: tuple[ComponentScore, ...]
    explanation: str


@dataclass(frozen=True, slots=True)
class OpportunityScoring:
    scoring_id: UUID
    analysis_id: UUID
    scoring_version: str
    opportunities: tuple[ScoredOpportunity, ...]


def load_scoring_config() -> ScoringConfig:
    payload = json.loads(
        resources.files("resolvelab_worker")
        .joinpath("config", f"{SCORING_VERSION}.json")
        .read_text(encoding="utf-8")
    )
    weights = {str(key): float(value) for key, value in payload["weights"].items()}
    expected = {
        "volume",
        "repeatability",
        "resolution_consistency",
        "evidence_coverage",
        "estimated_effort",
        "value",
    }
    if payload["version"] != SCORING_VERSION or set(weights) != expected:
        raise ValueError("Opportunity scoring configuration has an unsupported shape")
    if not math.isclose(sum(weights.values()), 1.0, abs_tol=1e-9):
        raise ValueError("Opportunity scoring weights must sum to one")
    if any(weight < 0 or weight > 1 for weight in weights.values()):
        raise ValueError("Opportunity scoring weights must be ratios")
    return ScoringConfig(
        version=SCORING_VERSION,
        weights=weights,
        risk_penalty_weight=_ratio(payload["risk_penalty_weight"]),
        mandatory_review_score_cap=_ratio(payload["mandatory_review_score_cap"]),
        volume_full_score_share=_ratio(payload["volume_full_score_share"]),
    )


def score_opportunities(
    *,
    analysis_id: UUID,
    categories: tuple[OpportunityCategory, ...],
    tickets: tuple[OpportunityTicket, ...],
    config: ScoringConfig | None = None,
) -> OpportunityScoring:
    resolved_config = config or load_scoring_config()
    if not categories:
        raise ValueError("Opportunity scoring requires at least one category")
    if len({category.category_id for category in categories}) != len(categories):
        raise ValueError("Opportunity category identifiers must be unique")

    category_ids = {category.category_id for category in categories}
    if any(ticket.category_id not in category_ids for ticket in tickets):
        raise ValueError("Every opportunity ticket must belong to the supplied taxonomy")

    tickets_by_category = {
        category.category_id: tuple(
            ticket for ticket in tickets if ticket.category_id == category.category_id
        )
        for category in categories
    }
    total_train = sum(category.train_count for category in categories)
    if total_train <= 0:
        raise ValueError("Opportunity scoring requires train tickets")

    raw_value = {
        category.category_id: _raw_value(tickets_by_category[category.category_id])
        for category in categories
    }
    maximum_value = max(raw_value.values(), default=0.0)
    provisional: list[ScoredOpportunity] = []
    for category in categories:
        category_tickets = tickets_by_category[category.category_id]
        if len(category_tickets) != category.train_count:
            raise ValueError(
                "Opportunity scoring inputs must contain every train ticket exactly once"
            )
        risk_flags = _risk_flags(category, category_tickets)
        mandatory_review = bool(risk_flags) or category.disposition == "human_review"
        repeatability = _clamp(category.stability_score)
        resolution_consistency, resolution_samples = _resolution_consistency(category_tickets)
        evidence_coverage = _evidence_coverage(category_tickets)
        effort = _clamp(
            repeatability * 0.25 + resolution_consistency * 0.4 + evidence_coverage * 0.35
        )
        value = 0.0 if maximum_value == 0 else raw_value[category.category_id] / maximum_value
        components = (
            ComponentScore(
                key="volume",
                label="Volume",
                score=_clamp(
                    (category.train_count / total_train) / resolved_config.volume_full_score_share
                ),
                weight=resolved_config.weights["volume"],
                status="heuristic",
                formula="min(1, train share / configured full-score share)",
                sample_size=total_train,
            ),
            ComponentScore(
                key="repeatability",
                label="Repeatability",
                score=repeatability,
                weight=resolved_config.weights["repeatability"],
                status="heuristic",
                formula="train-cluster stability score clamped to [0, 1]",
                sample_size=category.train_count,
            ),
            ComponentScore(
                key="resolution_consistency",
                label="Resolution consistency",
                score=resolution_consistency,
                weight=resolved_config.weights["resolution_consistency"],
                status="heuristic" if resolution_samples >= 2 else "unavailable",
                formula="mean token overlap with the train-resolution medoid",
                sample_size=resolution_samples,
            ),
            ComponentScore(
                key="evidence_coverage",
                label="Evidence coverage",
                score=evidence_coverage,
                weight=resolved_config.weights["evidence_coverage"],
                status="heuristic",
                formula=(
                    "train tickets with a resolution, reply, or knowledge reference / train tickets"
                ),
                sample_size=category.train_count,
            ),
            ComponentScore(
                key="risk",
                label="Risk",
                score=1.0 if mandatory_review else 0.0,
                weight=-resolved_config.risk_penalty_weight,
                status="heuristic",
                formula="mandatory-review policy match or unstable category",
                sample_size=category.train_count,
            ),
            ComponentScore(
                key="estimated_effort",
                label="Estimated effort",
                score=effort,
                weight=resolved_config.weights["estimated_effort"],
                status="directional",
                formula="weighted ease from repeatability, consistency, and evidence coverage",
                sample_size=category.train_count,
            ),
            ComponentScore(
                key="value",
                label="Value",
                score=_clamp(value),
                weight=resolved_config.weights["value"],
                status="directional" if raw_value[category.category_id] else "unavailable",
                formula=(
                    "train volume x median observed resolution minutes, "
                    "normalised across categories"
                ),
                sample_size=sum(
                    ticket.resolution_minutes is not None for ticket in category_tickets
                ),
            ),
        )
        positive = sum(
            component.score * component.weight
            for component in components
            if component.key != "risk"
        )
        score = _clamp(positive - components[4].score * resolved_config.risk_penalty_weight)
        if mandatory_review:
            score = min(score, resolved_config.mandatory_review_score_cap)
        explanation = (
            "Mandatory human review overrides volume and value."
            if mandatory_review
            else "Ranked from train-only evidence using the published component weights."
        )
        provisional.append(
            ScoredOpportunity(
                opportunity_id=uuid5(
                    NAMESPACE_URL,
                    f"resolvelab:{analysis_id}:{resolved_config.version}:{category.category_id}",
                ),
                category_id=category.category_id,
                category_name=category.name,
                rank=0,
                score=round(score, 4),
                mandatory_review=mandatory_review,
                risk_flags=risk_flags,
                components=components,
                explanation=explanation,
            )
        )

    ordered = sorted(
        provisional,
        key=lambda item: (-item.score, item.category_name.casefold(), str(item.category_id)),
    )
    ranked = tuple(replace(item, rank=index) for index, item in enumerate(ordered, start=1))
    config_hash = hashlib.sha256(
        json.dumps(
            {
                "version": resolved_config.version,
                "weights": resolved_config.weights,
                "risk_penalty_weight": resolved_config.risk_penalty_weight,
                "mandatory_review_score_cap": resolved_config.mandatory_review_score_cap,
                "volume_full_score_share": resolved_config.volume_full_score_share,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return OpportunityScoring(
        scoring_id=uuid5(NAMESPACE_URL, f"resolvelab:{analysis_id}:{config_hash}"),
        analysis_id=analysis_id,
        scoring_version=resolved_config.version,
        opportunities=ranked,
    )


def _risk_flags(
    category: OpportunityCategory, tickets: tuple[OpportunityTicket, ...]
) -> tuple[str, ...]:
    searchable = (
        " ".join(
            (
                category.category_key,
                category.name,
                *category.historical_labels,
                *(ticket.subject for ticket in tickets),
                *(ticket.body for ticket in tickets),
            )
        )
        .casefold()
        .replace("_", " ")
    )
    return tuple(
        risk_flag
        for risk_flag, terms in _RISK_TERMS.items()
        if any(term in searchable for term in terms)
    )


def _resolution_consistency(tickets: tuple[OpportunityTicket, ...]) -> tuple[float, int]:
    token_sets = [
        _resolution_tokens(ticket.resolution_text or ticket.agent_reply or "")
        for ticket in tickets
        if ticket.resolution_text or ticket.agent_reply
    ]
    token_sets = [tokens for tokens in token_sets if tokens]
    if len(token_sets) < 2:
        return 0.0, len(token_sets)
    medoid = max(
        token_sets,
        key=lambda candidate: sum(_jaccard(candidate, other) for other in token_sets),
    )
    return round(sum(_jaccard(medoid, item) for item in token_sets) / len(token_sets), 4), len(
        token_sets
    )


def _resolution_tokens(value: str) -> frozenset[str]:
    return frozenset(
        token
        for token in re.findall(r"[a-z][a-z0-9-]+", value.casefold())
        if token not in _GENERIC_RESOLUTION_TERMS and not token.isdigit()
    )


def _jaccard(left: frozenset[str], right: frozenset[str]) -> float:
    union = left | right
    return 0.0 if not union else len(left & right) / len(union)


def _evidence_coverage(tickets: tuple[OpportunityTicket, ...]) -> float:
    if not tickets:
        return 0.0
    supported = sum(
        bool(ticket.resolution_text or ticket.agent_reply or ticket.knowledge_refs)
        for ticket in tickets
    )
    return round(supported / len(tickets), 4)


def _raw_value(tickets: tuple[OpportunityTicket, ...]) -> float:
    observed = [
        ticket.resolution_minutes
        for ticket in tickets
        if ticket.resolution_minutes is not None and ticket.resolution_minutes >= 0
    ]
    return 0.0 if not observed else len(tickets) * float(median(observed))


def _ratio(value: object) -> float:
    if not isinstance(value, int | float | str):
        raise ValueError("Opportunity scoring configuration values must be numeric")
    number = float(value)
    if not math.isfinite(number) or number < 0 or number > 1:
        raise ValueError("Opportunity scoring configuration values must be ratios")
    return number


def _clamp(value: float) -> float:
    return round(max(0.0, min(1.0, value)), 4)
