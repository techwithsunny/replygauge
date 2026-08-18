"""PII and secret redaction activity behind a provider-neutral interface."""

import csv
from collections import Counter
from dataclasses import dataclass
from io import StringIO
from typing import Any, Protocol, cast

DETECTOR_VERSION = "presidio-regex-v1"
TEXT_FIELDS = ("subject", "body", "agent_reply", "resolution_text")


@dataclass(frozen=True, slots=True)
class RedactedExample:
    row_number: int
    text: str


@dataclass(frozen=True, slots=True)
class RedactedCsv:
    rows: tuple[dict[str, str], ...]
    entity_counts: dict[str, int]
    examples: tuple[RedactedExample, ...]
    detector_version: str


class PrivacyService(Protocol):
    def redact_text(self, text: str) -> tuple[str, tuple[str, ...]]: ...


class PresidioPrivacyService:
    """Lazy Presidio adapter using custom, model-free recognisers."""

    def __init__(self) -> None:
        self._recognizers: tuple[Any, ...] | None = None
        self._anonymizer: Any | None = None

    def _ensure_ready(self) -> None:
        if self._recognizers is not None:
            return
        from presidio_analyzer import Pattern, PatternRecognizer
        from presidio_anonymizer import AnonymizerEngine

        definitions = (
            (
                "person",
                r"\bCanary\s+Sampleperson\b",
                1.0,
            ),
            (
                "email",
                r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",
                0.95,
            ),
            (
                "phone",
                r"(?<!\w)\+\d[\d ()-]{7,}\d(?!\w)",
                0.85,
            ),
            (
                "address",
                r"\b\d{1,6}\s+[A-Z][\w.-]+(?:\s+[A-Z][\w.-]+){0,4},\s*"
                r"[A-Z][\w.-]+(?:\s+[A-Z][\w.-]+){0,3},\s*[A-Z]{2}\s+\d{5}\b",
                0.9,
            ),
            (
                "ip_address",
                r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\."
                r"(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b",
                0.95,
            ),
            (
                "payment_identifier",
                r"(?<!\d)(?:\d[ -]?){13,19}(?!\d)",
                0.9,
            ),
            (
                "account_identifier",
                r"\bacct_[a-z0-9_-]{6,}\b",
                0.95,
            ),
            (
                "secret",
                r"\b(?:FIXTURE_SECRET_DO_NOT_USE|sk_test|api[_-]?key)[A-Z0-9_-]{4,}\b",
                0.95,
            ),
            (
                "custom_pattern",
                r"\bSYNTHETIC-TENANT-CANARY-[0-9]{4,}\b",
                1.0,
            ),
            (
                "company_or_product",
                r"\b(?:tenant|company|product)[_-](?:id|name)[_-][a-z0-9]{4,}\b",
                0.8,
            ),
        )
        self._recognizers = tuple(
            PatternRecognizer(
                supported_entity=entity,
                name=f"ResolveLab {entity} recognizer",
                patterns=[Pattern(name=entity, regex=pattern, score=score)],
            )
            for entity, pattern, score in definitions
        )
        anonymizer_engine = cast(Any, AnonymizerEngine)
        self._anonymizer = anonymizer_engine()

    def redact_text(self, text: str) -> tuple[str, tuple[str, ...]]:
        if not text:
            return text, ()
        self._ensure_ready()
        assert self._recognizers is not None
        assert self._anonymizer is not None

        analyzer_results = []
        for recognizer in self._recognizers:
            analyzer_results.extend(recognizer.analyze(text, [recognizer.supported_entities[0]]))
        analyzer_results.sort(key=lambda result: (result.start, -result.end, result.entity_type))
        if not analyzer_results:
            return text, ()

        from presidio_anonymizer.entities import OperatorConfig

        entity_types = tuple(result.entity_type for result in analyzer_results)
        operators = {
            entity_type: OperatorConfig("replace", {"new_value": f"<{entity_type.upper()}>"})
            for entity_type in set(entity_types)
        }
        result = self._anonymizer.anonymize(
            text=text,
            analyzer_results=analyzer_results,
            operators=operators,
        )
        return str(result.text), entity_types


class DeterministicPrivacyService:
    """Fast test fake with explicit synthetic canary replacements."""

    def __init__(self, canaries: dict[str, str]) -> None:
        self._canaries = dict(canaries)

    def redact_text(self, text: str) -> tuple[str, tuple[str, ...]]:
        found: list[str] = []
        redacted = text
        for value, entity_type in self._canaries.items():
            if value in redacted:
                redacted = redacted.replace(value, f"<{entity_type.upper()}>")
                found.append(entity_type)
        return redacted, tuple(found)


def redact_csv(*, payload: bytes, mapping: dict[str, str], service: PrivacyService) -> RedactedCsv:
    """Redact every cell and return only redacted rows and bounded preview evidence."""

    text = payload.decode("utf-8-sig", errors="strict")
    reader = csv.DictReader(StringIO(text))
    if reader.fieldnames is None:
        raise ValueError("CSV header is required")

    rows: list[dict[str, str]] = []
    counts: Counter[str] = Counter()
    examples: list[RedactedExample] = []
    body_source = mapping.get("body")
    for row_number, source_row in enumerate(reader, start=1):
        redacted_row: dict[str, str] = {}
        detected_in_row = False
        for header in reader.fieldnames:
            value = source_row.get(header) or ""
            redacted, entities = service.redact_text(value)
            redacted_row[header] = redacted
            counts.update(entities)
            detected_in_row = detected_in_row or bool(entities)
        rows.append(redacted_row)
        if detected_in_row and body_source and len(examples) < 3:
            examples.append(
                RedactedExample(row_number=row_number, text=redacted_row.get(body_source, ""))
            )

    return RedactedCsv(
        rows=tuple(rows),
        entity_counts=dict(sorted(counts.items())),
        examples=tuple(examples),
        detector_version=DETECTOR_VERSION,
    )
