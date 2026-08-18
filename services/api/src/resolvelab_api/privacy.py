"""Wire-safe privacy scan contracts."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class StrictPrivacyModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PrivacyScanRequest(StrictPrivacyModel):
    acknowledge_synthetic_only: Literal[True]


class PrivacyPreviewExample(StrictPrivacyModel):
    row_number: Annotated[int, Field(ge=1, le=5_000)]
    text: Annotated[str, Field(max_length=20_000)]


class PrivacyScanResponse(StrictPrivacyModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    dataset_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    detector_version: Annotated[str, Field(min_length=1, max_length=80)]
    status: Literal["awaiting_approval"] = "awaiting_approval"
    entity_counts: dict[str, Annotated[int, Field(ge=1)]]
    examples: list[PrivacyPreviewExample]
    warning: Literal[
        "Automated detection reduces risk but cannot guarantee that all sensitive data was found."
    ] = "Automated detection reduces risk but cannot guarantee that all sensitive data was found."


class PrivacyApprovalRequest(StrictPrivacyModel):
    confirm_mapping: Literal[True]
    confirm_redacted_preview: Literal[True]
    accept_residual_risk: Literal[True]


class PrivacyApprovalResponse(StrictPrivacyModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    status: Literal["approved"] = "approved"
    approved_at: datetime
    approver_user_id: Annotated[str, Field(min_length=1, max_length=255)]
    dataset_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    mapping_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    redaction_version: Annotated[str, Field(min_length=1, max_length=80)]
