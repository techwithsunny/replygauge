"""Provider-neutral, train-only category discovery for redacted tickets."""

import hashlib
import math
import re
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Literal, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

import numpy as np
from numpy.typing import NDArray
from sklearn.cluster import KMeans  # type: ignore[import-untyped]
from sklearn.feature_extraction.text import (  # type: ignore[import-untyped]
    HashingVectorizer,
    TfidfVectorizer,
)
from sklearn.metrics import adjusted_rand_score, silhouette_score  # type: ignore[import-untyped]

PIPELINE_VERSION = "category-pipeline-v1"
EMBEDDING_VERSION = "local-hashing-256-v1"
NAMING_VERSION = "tfidf-historical-v1"
DEFAULT_SPLIT_SEED = 20_260_817
EMBEDDING_DIMENSIONS = 256
GENERIC_TERMS = frozenset(
    {
        "demo",
        "example",
        "sample",
        "synthetic",
        "support",
        "ticket",
        "workspace",
    }
)


@dataclass(frozen=True, slots=True)
class RedactedTicket:
    ticket_id: UUID
    subject: str
    body: str
    historical_category: str | None
    source_ticket_id: str | None = None


@dataclass(frozen=True, slots=True)
class TextEmbedding:
    text_hash: str
    vector: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class AssignedTicket:
    ticket_id: UUID
    split: Literal["train", "validation", "test"]
    discovered_category_id: UUID


@dataclass(frozen=True, slots=True)
class CategoryEvidence:
    ticket_id: UUID
    redacted_text: str


@dataclass(frozen=True, slots=True)
class HistoricalLabel:
    label: str
    train_count: int


@dataclass(frozen=True, slots=True)
class DiscoveredCategory:
    category_id: UUID
    category_key: str
    name: str
    disposition: Literal["stable", "human_review"]
    ticket_count: int
    train_count: int
    validation_count: int
    test_count: int
    stability_score: float
    historical_labels: tuple[HistoricalLabel, ...]
    representative_evidence: tuple[CategoryEvidence, ...]


@dataclass(frozen=True, slots=True)
class SplitSummary:
    train: int
    validation: int
    test: int


@dataclass(frozen=True, slots=True)
class CategoryAnalysis:
    analysis_id: UUID
    dataset_hash: str
    split_seed: int
    split: SplitSummary
    pipeline_version: str
    embedding_version: str
    naming_version: str
    stability_score: float
    cache_hits: int
    cache_misses: int
    categories: tuple[DiscoveredCategory, ...]
    assignments: tuple[AssignedTicket, ...]
    embeddings_to_cache: tuple[TextEmbedding, ...]


class EmbeddingProvider(Protocol):
    @property
    def version(self) -> str: ...

    def embed(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]: ...


class LocalHashingEmbeddingProvider:
    """Deterministic, account-free local baseline behind the embedding port."""

    @property
    def version(self) -> str:
        return EMBEDDING_VERSION

    def embed(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        if not texts:
            return ()
        matrix = HashingVectorizer(
            alternate_sign=False,
            n_features=EMBEDDING_DIMENSIONS,
            ngram_range=(1, 2),
            norm="l2",
            stop_words="english",
        ).transform(texts)
        return tuple(tuple(float(value) for value in row) for row in matrix.toarray())


class CategoryPipeline:
    def __init__(self, embedding_provider: EmbeddingProvider | None = None) -> None:
        self._embedding_provider = embedding_provider or LocalHashingEmbeddingProvider()

    def analyse(
        self,
        *,
        tickets: tuple[RedactedTicket, ...],
        dataset_id: UUID,
        dataset_hash: str,
        split_seed: int = DEFAULT_SPLIT_SEED,
        cached_embeddings: Mapping[str, tuple[float, ...]] | None = None,
    ) -> CategoryAnalysis:
        if len(tickets) < 20:
            raise ValueError("Category discovery requires at least 20 redacted tickets")
        if len({ticket.ticket_id for ticket in tickets}) != len(tickets):
            raise ValueError("Ticket identifiers must be unique")
        if not re.fullmatch(r"[a-f0-9]{64}", dataset_hash):
            raise ValueError("Dataset hash must be a lowercase SHA-256 digest")

        split_by_id = _deterministic_split(tickets, split_seed)
        train = tuple(ticket for ticket in tickets if split_by_id[ticket.ticket_id] == "train")
        validation = tuple(
            ticket for ticket in tickets if split_by_id[ticket.ticket_id] == "validation"
        )
        test = tuple(ticket for ticket in tickets if split_by_id[ticket.ticket_id] == "test")
        ordered = train + validation + test
        texts = tuple(_ticket_text(ticket) for ticket in ordered)
        text_hashes = tuple(_text_hash(text) for text in texts)
        vectors, additions, cache_hits = self._resolve_embeddings(
            texts=texts,
            text_hashes=text_hashes,
            cached_embeddings=cached_embeddings or {},
        )
        train_count = len(train)
        train_vectors = vectors[:train_count]
        cluster_count = _select_cluster_count(train_vectors, split_seed)
        primary = KMeans(n_clusters=cluster_count, n_init=20, random_state=split_seed)
        train_labels = primary.fit_predict(train_vectors)
        alternate = KMeans(n_clusters=cluster_count, n_init=20, random_state=split_seed + 1)
        alternate_labels = alternate.fit_predict(train_vectors)
        stability = round(float(adjusted_rand_score(train_labels, alternate_labels)), 4)
        cluster_stabilities = _cluster_stabilities(train_labels, alternate_labels)

        remaining_vectors = vectors[train_count:]
        remaining_labels = (
            primary.predict(remaining_vectors)
            if len(remaining_vectors)
            else np.asarray([], dtype=np.int64)
        )
        all_labels = np.concatenate((train_labels, remaining_labels))
        analysis_id = category_analysis_id(
            dataset_id=dataset_id,
            dataset_hash=dataset_hash,
            split_seed=split_seed,
            embedding_version=self._embedding_provider.version,
        )
        categories, category_id_by_label = _build_categories(
            analysis_id=analysis_id,
            ordered=ordered,
            splits=tuple(split_by_id[ticket.ticket_id] for ticket in ordered),
            texts=texts,
            vectors=vectors,
            train_count=train_count,
            labels=all_labels,
            train_labels=train_labels,
            centroids=primary.cluster_centers_,
            cluster_stabilities=cluster_stabilities,
        )
        assignments = tuple(
            AssignedTicket(
                ticket_id=ticket.ticket_id,
                split=split_by_id[ticket.ticket_id],
                discovered_category_id=category_id_by_label[int(label)],
            )
            for ticket, label in zip(ordered, all_labels, strict=True)
        )
        return CategoryAnalysis(
            analysis_id=analysis_id,
            dataset_hash=dataset_hash,
            split_seed=split_seed,
            split=SplitSummary(
                train=len(train),
                validation=len(validation),
                test=len(test),
            ),
            pipeline_version=PIPELINE_VERSION,
            embedding_version=self._embedding_provider.version,
            naming_version=NAMING_VERSION,
            stability_score=stability,
            cache_hits=cache_hits,
            cache_misses=len(additions),
            categories=categories,
            assignments=assignments,
            embeddings_to_cache=additions,
        )

    def _resolve_embeddings(
        self,
        *,
        texts: tuple[str, ...],
        text_hashes: tuple[str, ...],
        cached_embeddings: Mapping[str, tuple[float, ...]],
    ) -> tuple[NDArray[np.float64], tuple[TextEmbedding, ...], int]:
        resolved: dict[str, tuple[float, ...]] = {}
        hits = 0
        missing_hashes: list[str] = []
        missing_texts: list[str] = []
        for text_hash, text in zip(text_hashes, texts, strict=True):
            cached = cached_embeddings.get(text_hash)
            if cached is not None:
                if len(cached) != EMBEDDING_DIMENSIONS:
                    raise ValueError("Cached embedding dimension does not match provider")
                resolved[text_hash] = cached
                hits += 1
            elif text_hash not in resolved and text_hash not in missing_hashes:
                missing_hashes.append(text_hash)
                missing_texts.append(text)

        computed = self._embedding_provider.embed(tuple(missing_texts)) if missing_texts else ()
        if len(computed) != len(missing_hashes):
            raise ValueError("Embedding provider returned an unexpected vector count")
        additions: list[TextEmbedding] = []
        for text_hash, vector in zip(missing_hashes, computed, strict=True):
            if len(vector) != EMBEDDING_DIMENSIONS:
                raise ValueError("Embedding provider returned an unexpected dimension")
            resolved[text_hash] = vector
            additions.append(TextEmbedding(text_hash=text_hash, vector=vector))

        matrix = np.asarray([resolved[text_hash] for text_hash in text_hashes], dtype=np.float64)
        return matrix, tuple(additions), hits


def category_disposition(
    *, train_count: int, total_train_count: int, stability_score: float
) -> Literal["stable", "human_review"]:
    minimum_cluster_size = max(5, math.ceil(total_train_count * 0.02))
    if train_count < minimum_cluster_size or stability_score < 0.6:
        return "human_review"
    return "stable"


def category_analysis_id(
    *,
    dataset_id: UUID,
    dataset_hash: str,
    split_seed: int,
    embedding_version: str = EMBEDDING_VERSION,
) -> UUID:
    return uuid5(
        NAMESPACE_URL,
        f"resolvelab:{dataset_id}:{dataset_hash}:{split_seed}:{PIPELINE_VERSION}:"
        f"{embedding_version}:{NAMING_VERSION}",
    )


def _deterministic_split(
    tickets: tuple[RedactedTicket, ...], split_seed: int
) -> dict[UUID, Literal["train", "validation", "test"]]:
    grouped: dict[str, list[RedactedTicket]] = defaultdict(list)
    for ticket in tickets:
        grouped[ticket.historical_category or "__unlabelled__"].append(ticket)
    assignments: dict[UUID, Literal["train", "validation", "test"]] = {}
    counts = {group_name: len(items) for group_name, items in grouped.items()}
    train_counts = _apportion(
        counts,
        target=len(tickets) * 70 // 100,
        ratio=Fraction(7, 10),
        capacity=counts,
    )
    remaining_capacity = {
        group_name: counts[group_name] - train_counts[group_name] for group_name in counts
    }
    validation_counts = _apportion(
        counts,
        target=len(tickets) * 15 // 100,
        ratio=Fraction(3, 20),
        capacity=remaining_capacity,
    )
    for group_name in sorted(grouped):
        ordered = sorted(
            grouped[group_name],
            key=lambda ticket: hashlib.sha256(
                f"{split_seed}:{ticket.source_ticket_id or ticket.ticket_id}".encode()
            ).hexdigest(),
        )
        train_end = train_counts[group_name]
        validation_end = train_end + validation_counts[group_name]
        for index, ticket in enumerate(ordered):
            split: Literal["train", "validation", "test"]
            if index < train_end:
                split = "train"
            elif index < validation_end:
                split = "validation"
            else:
                split = "test"
            assignments[ticket.ticket_id] = split
    return assignments


def _apportion(
    counts: Mapping[str, int],
    *,
    target: int,
    ratio: Fraction,
    capacity: Mapping[str, int],
) -> dict[str, int]:
    allocations = {
        key: min(capacity[key], count * ratio.numerator // ratio.denominator)
        for key, count in counts.items()
    }
    remaining = target - sum(allocations.values())
    ranked = sorted(
        counts,
        key=lambda key: (
            -(counts[key] * ratio.numerator % ratio.denominator),
            key,
        ),
    )
    while remaining > 0:
        progressed = False
        for key in ranked:
            if allocations[key] >= capacity[key]:
                continue
            allocations[key] += 1
            remaining -= 1
            progressed = True
            if remaining == 0:
                break
        if not progressed:
            raise ValueError("Split allocation exceeds available tickets")
    return allocations


def _select_cluster_count(vectors: NDArray[np.float64], split_seed: int) -> int:
    distinct_vectors = int(np.unique(vectors, axis=0).shape[0])
    if distinct_vectors == 1:
        return 1
    maximum = min(8, max(2, len(vectors) // 10), len(vectors) - 1, distinct_vectors)
    best_count = 2
    best_score = float("-inf")
    for count in range(2, maximum + 1):
        model = KMeans(n_clusters=count, n_init=10, random_state=split_seed)
        labels = model.fit_predict(vectors)
        if len(set(int(label) for label in labels)) < 2:
            continue
        score = float(silhouette_score(vectors, labels, metric="cosine"))
        if score > best_score:
            best_count = count
            best_score = score
    return best_count


def _build_categories(
    *,
    analysis_id: UUID,
    ordered: tuple[RedactedTicket, ...],
    splits: tuple[Literal["train", "validation", "test"], ...],
    texts: tuple[str, ...],
    vectors: NDArray[np.float64],
    train_count: int,
    labels: NDArray[np.int64],
    train_labels: NDArray[np.int64],
    centroids: NDArray[np.float64],
    cluster_stabilities: Mapping[int, float],
) -> tuple[tuple[DiscoveredCategory, ...], dict[int, UUID]]:
    train_texts = texts[:train_count]
    tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), min_df=2)
    try:
        term_matrix = tfidf.fit_transform(train_texts)
        terms = tfidf.get_feature_names_out()
    except ValueError:
        term_matrix = None
        terms = np.asarray([], dtype=np.str_)
    category_rows: list[tuple[int, str, str, Literal["stable", "human_review"], float]] = []
    for label in sorted(set(int(value) for value in train_labels)):
        indexes = np.flatnonzero(train_labels == label)
        historical: Counter[str] = Counter()
        for index in indexes:
            historical_label = ordered[index].historical_category
            if historical_label:
                historical[historical_label] += 1
        name, key = _category_name(indexes, historical, term_matrix, terms)
        category_stability = cluster_stabilities[label]
        disposition = category_disposition(
            train_count=len(indexes),
            total_train_count=train_count,
            stability_score=category_stability,
        )
        if term_matrix is None or key == "discovered-unresolved":
            disposition = "human_review"
        if disposition == "human_review":
            name = f"Other — {name}"
        category_rows.append(
            (label, f"{key}-cluster-{label + 1}", name, disposition, category_stability)
        )
    category_rows.sort(key=lambda row: (row[1], row[0]))

    category_id_by_label: dict[int, UUID] = {}
    results: list[DiscoveredCategory] = []
    for label, key, name, disposition, category_stability in category_rows:
        category_id = uuid5(NAMESPACE_URL, f"resolvelab:{analysis_id}:{key}:{label}")
        category_id_by_label[label] = category_id
        train_indexes = np.flatnonzero(train_labels == label)
        all_indexes = np.flatnonzero(labels == label)
        distances = np.linalg.norm(vectors[train_indexes] - centroids[label], axis=1)
        evidence_indexes = train_indexes[np.argsort(distances)[:3]]
        historical = Counter[str]()
        for index in train_indexes:
            historical_label = ordered[index].historical_category
            if historical_label:
                historical[historical_label] += 1
        results.append(
            DiscoveredCategory(
                category_id=category_id,
                category_key=key,
                name=name,
                disposition=disposition,
                ticket_count=len(all_indexes),
                train_count=len(train_indexes),
                validation_count=sum(splits[index] == "validation" for index in all_indexes),
                test_count=sum(splits[index] == "test" for index in all_indexes),
                stability_score=category_stability,
                historical_labels=tuple(
                    HistoricalLabel(label=item, train_count=count)
                    for item, count in sorted(
                        historical.items(), key=lambda pair: (-pair[1], pair[0])
                    )
                ),
                representative_evidence=tuple(
                    CategoryEvidence(
                        ticket_id=ordered[index].ticket_id,
                        redacted_text=ordered[index].body[:280],
                    )
                    for index in evidence_indexes
                ),
            )
        )
    return tuple(results), category_id_by_label


def _cluster_stabilities(
    primary: NDArray[np.int64], alternate: NDArray[np.int64]
) -> dict[int, float]:
    scores: dict[int, float] = {}
    alternate_labels = set(int(value) for value in alternate)
    for label in set(int(value) for value in primary):
        primary_members = set(int(index) for index in np.flatnonzero(primary == label))
        best = 0.0
        for alternate_label in alternate_labels:
            alternate_members = set(
                int(index) for index in np.flatnonzero(alternate == alternate_label)
            )
            union = primary_members | alternate_members
            best = max(best, len(primary_members & alternate_members) / len(union))
        scores[label] = round(best, 4)
    return scores


def _category_name(
    indexes: NDArray[np.int64],
    historical: Counter[str],
    term_matrix: Any,
    terms: NDArray[np.str_],
) -> tuple[str, str]:
    if historical:
        label, count = historical.most_common(1)[0]
        if count / len(indexes) >= 0.6:
            return label.replace("_", " ").title(), f"discovered-{_slug(label)}"
    if term_matrix is None:
        return "Unresolved pattern", "discovered-unresolved"
    means = np.asarray(term_matrix[indexes].mean(axis=0)).ravel()
    ranked_terms = [
        str(terms[index])
        for index in np.argsort(means)[::-1]
        if str(terms[index]).split()[0] not in GENERIC_TERMS
    ][:2]
    name = " / ".join(ranked_terms).title() if ranked_terms else "Unresolved pattern"
    return name, f"discovered-{_slug('-'.join(ranked_terms) or 'unresolved')}"


def _ticket_text(ticket: RedactedTicket) -> str:
    return f"{ticket.subject.strip()}\n{ticket.body.strip()}".strip()


def _text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:80]
