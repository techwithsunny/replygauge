from dataclasses import replace
from uuid import NAMESPACE_URL, uuid5

from resolvelab_worker.categories import (
    EMBEDDING_DIMENSIONS,
    CategoryPipeline,
    LocalHashingEmbeddingProvider,
    RedactedTicket,
    category_disposition,
)

DATASET_HASH = "a" * 64
DATASET_ID = uuid5(NAMESPACE_URL, "resolvelab:test:dataset")


class RecordingProvider:
    def __init__(self) -> None:
        self.delegate = LocalHashingEmbeddingProvider()
        self.calls: list[tuple[str, ...]] = []

    @property
    def version(self) -> str:
        return self.delegate.version

    def embed(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        self.calls.append(texts)
        return self.delegate.embed(texts)


def tickets() -> tuple[RedactedTicket, ...]:
    groups = (
        ("password_access", "Password reset loop blocks account access"),
        ("invoice_question", "Invoice seat charge needs billing explanation"),
        ("integration_setup", "Webhook connector mapping fails setup check"),
    )
    return tuple(
        RedactedTicket(
            ticket_id=uuid5(NAMESPACE_URL, f"resolvelab:test:{label}:{index}"),
            subject=label.replace("_", " "),
            body=f"{text}. Redacted example variation {index % 4}.",
            historical_category=label,
            source_ticket_id=f"{label}-{index}",
        )
        for label, text in groups
        for index in range(30)
    )


def test_pipeline_is_deterministic_and_links_train_only_redacted_evidence() -> None:
    first = CategoryPipeline().analyse(
        tickets=tickets(), dataset_id=DATASET_ID, dataset_hash=DATASET_HASH
    )
    second = CategoryPipeline().analyse(
        tickets=tickets(), dataset_id=DATASET_ID, dataset_hash=DATASET_HASH
    )

    assert first.analysis_id == second.analysis_id
    assert first.split.train == 63
    assert first.split.validation == 13
    assert first.split.test == 14
    assert first.categories == second.categories
    assert sum(category.ticket_count for category in first.categories) == 90
    train_ids = {
        assignment.ticket_id for assignment in first.assignments if assignment.split == "train"
    }
    assert all(
        evidence.ticket_id in train_ids
        for category in first.categories
        for evidence in category.representative_evidence
    )
    assert all(
        "Redacted example" in evidence.redacted_text
        for category in first.categories
        for evidence in category.representative_evidence
    )


def test_validation_and_test_text_cannot_change_discovered_taxonomy() -> None:
    baseline = CategoryPipeline().analyse(
        tickets=tickets(), dataset_id=DATASET_ID, dataset_hash=DATASET_HASH
    )
    non_train = {
        assignment.ticket_id for assignment in baseline.assignments if assignment.split != "train"
    }
    mutated = tuple(
        replace(ticket, subject="OUT OF DISTRIBUTION", body="unrelated holdout-only language")
        if ticket.ticket_id in non_train
        else ticket
        for ticket in tickets()
    )
    changed = CategoryPipeline().analyse(
        tickets=mutated, dataset_id=DATASET_ID, dataset_hash=DATASET_HASH
    )

    baseline_taxonomy = [
        (
            category.category_key,
            category.name,
            category.disposition,
            category.stability_score,
            category.historical_labels,
            category.representative_evidence,
        )
        for category in baseline.categories
    ]
    changed_taxonomy = [
        (
            category.category_key,
            category.name,
            category.disposition,
            category.stability_score,
            category.historical_labels,
            category.representative_evidence,
        )
        for category in changed.categories
    ]
    assert changed_taxonomy == baseline_taxonomy


def test_embeddings_are_cached_by_redacted_text_hash() -> None:
    provider = RecordingProvider()
    pipeline = CategoryPipeline(provider)
    first = pipeline.analyse(tickets=tickets(), dataset_id=DATASET_ID, dataset_hash=DATASET_HASH)
    assert first.cache_misses > 0
    assert all(len(item.vector) == EMBEDDING_DIMENSIONS for item in first.embeddings_to_cache)

    provider.calls.clear()
    cached = {item.text_hash: item.vector for item in first.embeddings_to_cache}
    second = pipeline.analyse(
        tickets=tickets(),
        dataset_id=DATASET_ID,
        dataset_hash=DATASET_HASH,
        cached_embeddings=cached,
    )

    assert provider.calls == []
    assert second.cache_misses == 0
    assert second.cache_hits == len(tickets())


def test_small_or_unstable_clusters_require_human_review() -> None:
    assert category_disposition(train_count=4, total_train_count=100, stability_score=1.0) == (
        "human_review"
    )
    assert category_disposition(train_count=40, total_train_count=100, stability_score=0.4) == (
        "human_review"
    )
    assert category_disposition(train_count=40, total_train_count=100, stability_score=0.9) == (
        "stable"
    )


def test_uninformative_text_becomes_other_and_requires_review() -> None:
    uninformative = tuple(
        RedactedTicket(
            ticket_id=uuid5(NAMESPACE_URL, f"resolvelab:test:uninformative:{index}"),
            source_ticket_id=f"EMPTY-{index}",
            subject="",
            body="the and or",
            historical_category=None,
        )
        for index in range(30)
    )
    analysis = CategoryPipeline().analyse(
        tickets=uninformative,
        dataset_id=DATASET_ID,
        dataset_hash=DATASET_HASH,
    )

    assert len(analysis.categories) == 1
    assert analysis.categories[0].name == "Other — Unresolved pattern"
    assert analysis.categories[0].disposition == "human_review"
