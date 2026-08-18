"""Ephemeral delivery metadata for public-sample exports."""

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from pydantic import Field

from .evaluation.models import StrictApiModel
from .implementation_brief import ImplementationBriefExport
from .n8n_export import N8nWorkflowExport

SAMPLE_EXPORT_LIFETIME = timedelta(minutes=15)


class SampleExportArtifact(StrictApiModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    export_id: str
    run_id: str
    export_type: Literal["markdown_brief", "n8n_template"]
    status: Literal["ready"] = "ready"
    template_version: str
    filename: str
    content_type: str
    checksum: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    created_at: str
    expires_at: str
    requires_review: Literal[True] = True
    warnings: tuple[str, ...]
    setup_instructions: tuple[str, ...]
    content: str


def deliver_sample_export(
    export: ImplementationBriefExport | N8nWorkflowExport,
    *,
    generated_at: datetime | None = None,
) -> SampleExportArtifact:
    """Wrap a safe generated artifact in an honest, short-lived preview contract."""

    created_at = generated_at or datetime.now(UTC)
    if created_at.tzinfo is None:
        raise ValueError("generated_at must be timezone aware")
    created_at = created_at.astimezone(UTC)
    expires_at = created_at + SAMPLE_EXPORT_LIFETIME
    warnings: tuple[str, ...]
    setup_instructions: tuple[str, ...]

    if isinstance(export, ImplementationBriefExport):
        export_type: Literal["markdown_brief", "n8n_template"] = "markdown_brief"
        template_version = export.template_version
        content = export.markdown
        warnings = (
            "Synthetic evaluation only; projections are not production performance guarantees.",
            "The brief contains aggregate results and no ticket examples.",
            "Review every metric status, assumption, and configuration identifier before sharing.",
        )
        setup_instructions = (
            "Verify the run and configuration identifiers against the results page.",
            "Review projected, measured, estimated, and heuristic labels without removing them.",
            "Store or circulate the file only after an accountable human approves the brief.",
        )
    else:
        export_type = "n8n_template"
        template_version = export.template_schema_version
        content = export.workflow_json
        warnings = (
            (
                "Disabled implementation template only; importing it does not make it production "
                "ready."
            ),
            (
                "The workflow contains no credentials, endpoints, schedules, or active outbound "
                "actions."
            ),
            "Redaction, retrieval, drafting, and human approval remain explicit placeholders.",
        )
        setup_instructions = (
            "Import into a private n8n 2.33.1 instance and confirm the workflow remains inactive.",
            (
                "Inspect every node, branch, threshold, and the synthetic example before "
                "configuration."
            ),
            (
                "Configure approved redaction, evidence, model-gateway, and authenticated approval "
                "steps."
            ),
            "Run a privacy-approved shadow evaluation before considering any activation.",
        )

    calculated_checksum = f"sha256:{hashlib.sha256(content.encode('utf-8')).hexdigest()}"
    if calculated_checksum != export.checksum:
        raise ValueError("export checksum does not match generated content")
    created_text = _isoformat(created_at)
    export_id = str(
        uuid5(
            NAMESPACE_URL,
            f"sample-export:{export.run_id}:{export_type}:{created_text}:{export.checksum}",
        )
    )
    return SampleExportArtifact(
        export_id=export_id,
        run_id=export.run_id,
        export_type=export_type,
        template_version=template_version,
        filename=export.filename,
        content_type=export.content_type,
        checksum=export.checksum,
        created_at=created_text,
        expires_at=_isoformat(expires_at),
        warnings=warnings,
        setup_instructions=setup_instructions,
        content=content,
    )


def _isoformat(value: datetime) -> str:
    return value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
