from uuid import NAMESPACE_URL, uuid5

import pytest
from resolvelab_worker.opportunities import (
    OpportunityCategory,
    OpportunityTicket,
    load_scoring_config,
    score_opportunities,
)

ANALYSIS_ID = uuid5(NAMESPACE_URL, "resolvelab:test:opportunity-analysis")


def category(
    name: str,
    *,
    train_count: int = 6,
    stability: float = 0.9,
    disposition: str = "stable",
) -> OpportunityCategory:
    return OpportunityCategory(
        category_id=uuid5(NAMESPACE_URL, f"resolvelab:test:category:{name}"),
        category_key=name.casefold().replace(" ", "-"),
        name=name,
        disposition=disposition,  # type: ignore[arg-type]
        train_count=train_count,
        stability_score=stability,
        historical_labels=(name.casefold().replace(" ", "_"),),
    )


def tickets_for(
    item: OpportunityCategory, *, minutes: float | None = 30
) -> tuple[OpportunityTicket, ...]:
    return tuple(
        OpportunityTicket(
            ticket_id=uuid5(NAMESPACE_URL, f"resolvelab:test:{item.category_id}:{index}"),
            category_id=item.category_id,
            subject=f"{item.name} example",
            body=f"A redacted {item.name.casefold()} request with variation {index}.",
            agent_reply="Follow the documented steps and confirm the result.",
            resolution_text="Applied the documented steps and confirmed the result.",
            resolution_minutes=minutes,
            knowledge_refs=("kb-synthetic-v1",),
        )
        for index in range(item.train_count)
    )


def test_versioned_weights_are_complete_and_normalised() -> None:
    config = load_scoring_config()

    assert config.version == "opportunity-scoring-v1"
    assert sum(config.weights.values()) == pytest.approx(1)
    assert set(config.weights) == {
        "volume",
        "repeatability",
        "resolution_consistency",
        "evidence_coverage",
        "estimated_effort",
        "value",
    }


def test_mandatory_review_overrides_high_volume_and_value() -> None:
    security = category("Suspected security issue", train_count=18)
    how_to = category("Product how to", train_count=6)
    result = score_opportunities(
        analysis_id=ANALYSIS_ID,
        categories=(security, how_to),
        tickets=tickets_for(security, minutes=240) + tickets_for(how_to, minutes=20),
    )

    security_score = next(
        item for item in result.opportunities if item.category_id == security.category_id
    )
    how_to_score = next(
        item for item in result.opportunities if item.category_id == how_to.category_id
    )
    assert security_score.mandatory_review is True
    assert security_score.risk_flags == ("security",)
    assert security_score.score <= load_scoring_config().mandatory_review_score_cap
    assert how_to_score.score > security_score.score
    assert how_to_score.rank < security_score.rank


def test_component_boundaries_and_missing_value_evidence_are_explicit() -> None:
    unsupported = category("Unresolved pattern", stability=-1, disposition="human_review")
    result = score_opportunities(
        analysis_id=ANALYSIS_ID,
        categories=(unsupported,),
        tickets=tuple(
            OpportunityTicket(
                ticket_id=uuid5(NAMESPACE_URL, f"resolvelab:test:unsupported:{index}"),
                category_id=unsupported.category_id,
                subject="Unresolved",
                body="A redacted unresolved request.",
                agent_reply=None,
                resolution_text=None,
                resolution_minutes=None,
                knowledge_refs=(),
            )
            for index in range(unsupported.train_count)
        ),
    )

    opportunity = result.opportunities[0]
    components = {component.key: component for component in opportunity.components}
    assert all(0 <= component.score <= 1 for component in opportunity.components)
    assert components["repeatability"].score == 0
    assert components["resolution_consistency"].status == "unavailable"
    assert components["evidence_coverage"].score == 0
    assert components["value"].status == "unavailable"
    assert opportunity.mandatory_review is True


def test_ranking_ties_use_stable_category_name_order() -> None:
    beta = category("Beta workflow")
    alpha = category("Alpha workflow")
    first = score_opportunities(
        analysis_id=ANALYSIS_ID,
        categories=(beta, alpha),
        tickets=tickets_for(beta) + tickets_for(alpha),
    )
    second = score_opportunities(
        analysis_id=ANALYSIS_ID,
        categories=(alpha, beta),
        tickets=tickets_for(alpha) + tickets_for(beta),
    )

    assert [item.category_name for item in first.opportunities] == [
        "Alpha workflow",
        "Beta workflow",
    ]
    assert first.opportunities == second.opportunities
