"""Privacy-safe CSV upload contracts and deterministic validation."""

import csv
import hashlib
import re
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from io import StringIO
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAXIMUM_UPLOAD_BYTES = 10 * 1024 * 1024
MINIMUM_DATA_ROWS = 100
MAXIMUM_DATA_ROWS = 5_000
MAXIMUM_COLUMNS = 50
MAXIMUM_CELL_CHARACTERS = 20_000
MALFORMED_ROW_TOLERANCE = 0.01
COMPRESSED_FILE_SIGNATURES = (b"\x1f\x8b", b"BZh", b"PK\x03\x04", b"\xfd7zXZ\x00")
UPLOAD_REQUEST_LIFETIME_SECONDS = 300
RAW_DELETE_DEADLINE_HOURS = 24

CANONICAL_FIELDS = (
    "ticket_id",
    "body",
    "subject",
    "created_at",
    "category",
    "priority",
    "status",
    "agent_reply",
    "resolution_text",
    "resolution_minutes",
    "csat",
    "knowledge_refs",
)

_HEADER_ALIASES = {
    "id": "ticket_id",
    "ticket": "ticket_id",
    "ticket_id": "ticket_id",
    "description": "body",
    "body": "body",
    "conversation": "body",
    "ticket_body": "body",
    "subject": "subject",
    "title": "subject",
    "created": "created_at",
    "created_at": "created_at",
    "category": "category",
    "intent": "category",
    "priority": "priority",
    "status": "status",
    "agent_reply": "agent_reply",
    "reply": "agent_reply",
    "final_reply": "agent_reply",
    "resolution": "resolution_text",
    "resolution_text": "resolution_text",
    "resolution_minutes": "resolution_minutes",
    "time_to_resolution": "resolution_minutes",
    "csat": "csat",
    "knowledge_refs": "knowledge_refs",
}


class StrictIngestionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class UploadIntentRequest(StrictIngestionModel):
    declared_size_bytes: Annotated[int, Field(ge=1, le=MAXIMUM_UPLOAD_BYTES, strict=True)]
    content_type: Literal["text/csv"]
    dataset_name: Annotated[str, Field(min_length=1, max_length=120)] = "Uploaded dataset"

    @field_validator("dataset_name")
    @classmethod
    def dataset_name_is_safe(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or any(character in cleaned for character in "\r\n\t"):
            raise ValueError("dataset_name must be a single non-empty line")
        return cleaned


class UploadLimits(StrictIngestionModel):
    maximum_bytes: int = MAXIMUM_UPLOAD_BYTES
    minimum_rows: int = MINIMUM_DATA_ROWS
    maximum_rows: int = MAXIMUM_DATA_ROWS
    maximum_columns: int = MAXIMUM_COLUMNS
    maximum_cell_characters: int = MAXIMUM_CELL_CHARACTERS
    malformed_row_tolerance: float = MALFORMED_ROW_TOLERANCE


class UploadIntentResponse(StrictIngestionModel):
    contract_version: Literal["1.1.0"] = "1.1.0"
    dataset_id: UUID
    upload_url: str
    upload_method: Literal["PUT"] = "PUT"
    upload_headers: dict[str, str]
    expires_at: datetime
    raw_delete_due_at: datetime
    limits: UploadLimits = UploadLimits()


class CsvValidationRequest(StrictIngestionModel):
    column_mapping: Annotated[
        dict[str, str], Field(default_factory=dict, max_length=len(CANONICAL_FIELDS))
    ]

    @field_validator("column_mapping")
    @classmethod
    def mapping_uses_canonical_fields(cls, value: dict[str, str]) -> dict[str, str]:
        if any(field not in CANONICAL_FIELDS for field in value):
            raise ValueError("column_mapping contains an unknown canonical field")
        if len(set(value.values())) != len(value):
            raise ValueError("a source column can map to only one canonical field")
        return value


class ValidationSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


class ValidationIssue(StrictIngestionModel):
    code: str
    severity: ValidationSeverity
    message: str
    affected_rows: Annotated[int, Field(ge=0)] = 0


class CsvValidationResponse(StrictIngestionModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    status: Literal["valid", "invalid"]
    observed_size_bytes: Annotated[int, Field(ge=1, le=MAXIMUM_UPLOAD_BYTES)]
    content_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    row_count: Annotated[int, Field(ge=0, le=MAXIMUM_DATA_ROWS)]
    column_count: Annotated[int, Field(ge=0, le=MAXIMUM_COLUMNS)]
    headers: list[str]
    suggested_mapping: dict[str, str]
    applied_mapping: dict[str, str]
    reply_evaluation_available: bool
    issues: list[ValidationIssue]


@dataclass(frozen=True, slots=True)
class ValidationResult:
    response: CsvValidationResponse
    report_json: dict[str, object]


def validate_csv(
    *, dataset_id: UUID, payload: bytes, requested_mapping: dict[str, str]
) -> ValidationResult:
    issues: list[ValidationIssue] = []
    content_hash = hashlib.sha256(payload).hexdigest()
    if len(payload) > MAXIMUM_UPLOAD_BYTES:
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="file_too_large",
                severity=ValidationSeverity.ERROR,
                message=f"The CSV exceeds the {MAXIMUM_UPLOAD_BYTES}-byte limit.",
            ),
        )
    if payload.startswith(COMPRESSED_FILE_SIGNATURES):
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="compressed_input_unsupported",
                severity=ValidationSeverity.ERROR,
                message="Compressed or archive input is not supported; upload a plain UTF-8 CSV.",
            ),
        )
    try:
        text = payload.decode("utf-8-sig", errors="strict")
    except UnicodeDecodeError:
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="invalid_encoding",
                severity=ValidationSeverity.ERROR,
                message="The file must be valid UTF-8 CSV.",
            ),
        )

    if "\x00" in text:
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="nul_byte",
                severity=ValidationSeverity.ERROR,
                message="The CSV contains a null byte and cannot be processed safely.",
            ),
        )

    physical_lines = text.splitlines()
    if not physical_lines:
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="empty_file",
                severity=ValidationSeverity.ERROR,
                message="The CSV must contain a header and data rows.",
            ),
        )

    try:
        headers = _parse_line(physical_lines[0])
    except csv.Error:
        return _terminal_report(
            dataset_id=dataset_id,
            payload=payload,
            content_hash=content_hash,
            issue=ValidationIssue(
                code="malformed_header",
                severity=ValidationSeverity.ERROR,
                message="The CSV header is malformed.",
            ),
        )

    if len(headers) > MAXIMUM_COLUMNS:
        issues.append(
            ValidationIssue(
                code="too_many_columns",
                severity=ValidationSeverity.ERROR,
                message=f"The CSV exceeds the {MAXIMUM_COLUMNS}-column limit.",
            )
        )
    if not headers or any(not header.strip() for header in headers):
        issues.append(
            ValidationIssue(
                code="missing_header",
                severity=ValidationSeverity.ERROR,
                message="Every source column must have a non-empty header.",
            )
        )
    if len(set(headers)) != len(headers):
        issues.append(
            ValidationIssue(
                code="duplicate_header",
                severity=ValidationSeverity.ERROR,
                message="Source column headers must be unique.",
            )
        )

    suggested_mapping = _suggest_mapping(headers)
    applied_mapping = requested_mapping or suggested_mapping
    unknown_sources = sorted(set(applied_mapping.values()) - set(headers))
    if unknown_sources:
        issues.append(
            ValidationIssue(
                code="unknown_mapping_column",
                severity=ValidationSeverity.ERROR,
                message="One or more mapped source columns do not exist in the CSV.",
            )
        )
    if "body" not in applied_mapping:
        issues.append(
            ValidationIssue(
                code="body_mapping_required",
                severity=ValidationSeverity.ERROR,
                message="Map one source column to the required ticket body field.",
            )
        )
    if "ticket_id" not in applied_mapping:
        issues.append(
            ValidationIssue(
                code="ticket_ids_generated",
                severity=ValidationSeverity.WARNING,
                message="Stable ticket identifiers will be generated during redaction.",
            )
        )

    body_index = _mapped_index(headers, applied_mapping, "body")
    ticket_id_index = _mapped_index(headers, applied_mapping, "ticket_id")
    valid_rows = 0
    malformed_rows = 0
    oversized_rows = 0
    missing_body_rows = 0
    formula_like_rows = 0
    duplicate_ticket_ids = 0
    observed_ticket_ids: set[str] = set()

    for physical_line in physical_lines[1:]:
        try:
            row = _parse_line(physical_line)
        except csv.Error:
            malformed_rows += 1
            continue
        if len(row) != len(headers):
            malformed_rows += 1
            continue
        valid_rows += 1
        if any(len(cell) > MAXIMUM_CELL_CHARACTERS for cell in row):
            oversized_rows += 1
        if any(_is_formula_like(cell) for cell in row):
            formula_like_rows += 1
        if body_index is not None and not row[body_index].strip():
            missing_body_rows += 1
        if ticket_id_index is not None:
            ticket_id = row[ticket_id_index].strip()
            if ticket_id in observed_ticket_ids:
                duplicate_ticket_ids += 1
            elif ticket_id:
                observed_ticket_ids.add(ticket_id)

    total_data_lines = max(1, len(physical_lines) - 1)
    malformed_ratio = malformed_rows / total_data_lines
    if malformed_rows:
        issues.append(
            ValidationIssue(
                code="malformed_rows",
                severity=(
                    ValidationSeverity.ERROR
                    if malformed_ratio > MALFORMED_ROW_TOLERANCE
                    else ValidationSeverity.WARNING
                ),
                message=(
                    "Malformed rows exceed the 1% tolerance."
                    if malformed_ratio > MALFORMED_ROW_TOLERANCE
                    else "Malformed rows within the 1% tolerance will be skipped."
                ),
                affected_rows=malformed_rows,
            )
        )
    if valid_rows < MINIMUM_DATA_ROWS:
        issues.append(
            ValidationIssue(
                code="too_few_rows",
                severity=ValidationSeverity.ERROR,
                message=f"The CSV requires at least {MINIMUM_DATA_ROWS} valid data rows.",
                affected_rows=valid_rows,
            )
        )
    if valid_rows > MAXIMUM_DATA_ROWS:
        issues.append(
            ValidationIssue(
                code="too_many_rows",
                severity=ValidationSeverity.ERROR,
                message=f"The CSV exceeds the {MAXIMUM_DATA_ROWS}-row limit.",
                affected_rows=valid_rows,
            )
        )
        valid_rows = MAXIMUM_DATA_ROWS
    if oversized_rows:
        issues.append(
            ValidationIssue(
                code="oversized_cells",
                severity=ValidationSeverity.ERROR,
                message=f"One or more cells exceed {MAXIMUM_CELL_CHARACTERS} characters.",
                affected_rows=oversized_rows,
            )
        )
    if missing_body_rows:
        issues.append(
            ValidationIssue(
                code="missing_bodies",
                severity=ValidationSeverity.ERROR,
                message="Every valid row requires a non-empty mapped ticket body.",
                affected_rows=missing_body_rows,
            )
        )
    if duplicate_ticket_ids:
        issues.append(
            ValidationIssue(
                code="duplicate_ticket_ids",
                severity=ValidationSeverity.ERROR,
                message="Mapped ticket identifiers must be unique.",
                affected_rows=duplicate_ticket_ids,
            )
        )
    if formula_like_rows:
        issues.append(
            ValidationIssue(
                code="formula_like_values",
                severity=ValidationSeverity.WARNING,
                message="Formula-like values will be escaped in every generated CSV export.",
                affected_rows=formula_like_rows,
            )
        )

    reply_evaluation_available = any(
        field in applied_mapping for field in ("agent_reply", "resolution_text")
    )
    if not reply_evaluation_available:
        issues.append(
            ValidationIssue(
                code="reply_metrics_unavailable",
                severity=ValidationSeverity.WARNING,
                message="Map an agent reply or resolution column to enable reply-quality metrics.",
            )
        )

    status: Literal["valid", "invalid"] = (
        "invalid" if any(item.severity is ValidationSeverity.ERROR for item in issues) else "valid"
    )
    response = CsvValidationResponse(
        dataset_id=dataset_id,
        status=status,
        observed_size_bytes=len(payload),
        content_hash=content_hash,
        row_count=min(valid_rows, MAXIMUM_DATA_ROWS),
        column_count=min(len(headers), MAXIMUM_COLUMNS),
        headers=headers[:MAXIMUM_COLUMNS],
        suggested_mapping=suggested_mapping,
        applied_mapping=applied_mapping,
        reply_evaluation_available=reply_evaluation_available,
        issues=issues,
    )
    return ValidationResult(response=response, report_json=response.model_dump(mode="json"))


def escape_spreadsheet_formula(value: str) -> str:
    """Neutralise formula-like values before any future CSV export."""

    return f"'{value}" if _is_formula_like(value) else value


def _parse_line(line: str) -> list[str]:
    rows = list(csv.reader(StringIO(line), strict=True))
    if len(rows) != 1:
        raise csv.Error("expected exactly one physical CSV row")
    return rows[0]


def _suggest_mapping(headers: list[str]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for header in headers:
        canonical = _HEADER_ALIASES.get(_normalise_header(header))
        if canonical is not None and canonical not in mapping:
            mapping[canonical] = header
    return mapping


def _normalise_header(value: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", value.strip().lower())).strip("_")


def _mapped_index(headers: list[str], mapping: dict[str, str], canonical: str) -> int | None:
    source = mapping.get(canonical)
    if source is None or source not in headers:
        return None
    return headers.index(source)


def _is_formula_like(value: str) -> bool:
    return bool(value) and value[0] in "=+-@"


def _terminal_report(
    *, dataset_id: UUID, payload: bytes, content_hash: str, issue: ValidationIssue
) -> ValidationResult:
    response = CsvValidationResponse(
        dataset_id=dataset_id,
        status="invalid",
        observed_size_bytes=max(1, min(len(payload), MAXIMUM_UPLOAD_BYTES)),
        content_hash=content_hash,
        row_count=0,
        column_count=0,
        headers=[],
        suggested_mapping={},
        applied_mapping={},
        reply_evaluation_available=False,
        issues=[issue],
    )
    return ValidationResult(response=response, report_json=response.model_dump(mode="json"))
