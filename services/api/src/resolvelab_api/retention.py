"""Wire-safe retention and deletion contracts."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

BACKUP_ERASURE_STATEMENT = (
    "Encrypted backup copies may remain inaccessible until the rolling seven-day restore window "
    "expires."
)


class DatasetDeletionResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    contract_version: Literal["1.0.0"] = "1.0.0"
    dataset_id: UUID
    status: Literal["deleted"] = "deleted"
    completed_at: datetime
    raw_object_deleted: bool
    primary_storage: Literal["deleted"] = "deleted"
    backup_erasure: str = BACKUP_ERASURE_STATEMENT
