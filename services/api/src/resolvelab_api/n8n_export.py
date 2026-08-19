"""Generate a safely disabled n8n implementation template."""

import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field

from .evaluation.models import SampleEvaluationReport, StrictApiModel

N8N_TARGET: Literal["n8n@2.33.1"] = "n8n@2.33.1"
N8N_TEMPLATE_SCHEMA_VERSION: Literal["1.0.0"] = "1.0.0"
_TEMPLATE_PATH = Path(__file__).parent / "templates" / "n8n" / "implementation_workflow.v1.json"
_ALLOWED_NODE_TYPES = {
    "n8n-nodes-base.if",
    "n8n-nodes-base.manualTrigger",
    "n8n-nodes-base.noOp",
    "n8n-nodes-base.set",
    "n8n-nodes-base.stickyNote",
}
_REQUIRED_NODE_NAMES = {
    "Manual Trigger",
    "Example Synthetic Ticket",
    "Schema Validation",
    "PII Redaction Placeholder",
    "Category Router",
    "Evidence Retrieval Placeholder",
    "Draft Generation Placeholder",
    "Evidence Available?",
    "Confidence and Risk Gate",
    "Human Approval / Wait",
    "Success Outcome",
    "Review Outcome",
    "Insufficient Evidence Outcome",
    "Error Outcome",
}

type JsonValue = bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None


class N8nWorkflowExport(StrictApiModel):
    contract_version: Literal["1.0.0"] = "1.0.0"
    export_type: Literal["n8n_disabled_template"] = "n8n_disabled_template"
    target: Literal["n8n@2.33.1"] = N8N_TARGET
    template_schema_version: Literal["1.0.0"] = N8N_TEMPLATE_SCHEMA_VERSION
    run_id: str
    filename: str
    content_type: Literal["application/json; charset=utf-8"] = "application/json; charset=utf-8"
    checksum: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    active: Literal[False] = False
    contains_credentials: Literal[False] = False
    workflow_json: str


def generate_n8n_workflow(report: SampleEvaluationReport) -> N8nWorkflowExport:
    """Render and validate a deterministic, credential-free n8n workflow."""

    candidate = report.workflow_candidate
    replacements: dict[str, JsonValue] = {
        "__RUN_ID__": report.run.run_id,
        "__WORKFLOW_CANDIDATE_ID__": candidate.workflow_candidate_id,
        "__WORKFLOW_CANDIDATE_VERSION__": candidate.version,
        "__CATEGORY_KEY__": next(
            category.category_key
            for category in report.categories
            if category.category_id == candidate.category_id
        ),
        "__MIN_EVIDENCE_COVERAGE__": candidate.thresholds.minimum_evidence_coverage,
        "__MIN_CONFIDENCE_SCORE__": candidate.thresholds.minimum_confidence_score,
    }
    template: JsonValue = json.loads(_TEMPLATE_PATH.read_text(encoding="utf-8"))
    workflow = _replace_tokens(template, replacements)
    if not isinstance(workflow, dict):
        raise ValueError("n8n template root must be an object")
    validate_n8n_workflow(workflow)

    workflow_json = json.dumps(workflow, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
    checksum = hashlib.sha256(workflow_json.encode("utf-8")).hexdigest()
    return N8nWorkflowExport(
        run_id=report.run.run_id,
        filename=f"resolvelab-n8n-template-{report.run.run_id}.json",
        checksum=f"sha256:{checksum}",
        workflow_json=workflow_json,
    )


def validate_n8n_workflow(workflow: dict[str, JsonValue]) -> None:
    """Enforce the inactive, manual-only, non-secret export boundary."""

    if workflow.get("active") is not False:
        raise ValueError("generated n8n workflow must be inactive")
    nodes = workflow.get("nodes")
    if not isinstance(nodes, list) or not nodes:
        raise ValueError("generated n8n workflow must contain nodes")
    if not isinstance(nodes[0], dict) or nodes[0].get("type") != "n8n-nodes-base.manualTrigger":
        raise ValueError("generated n8n workflow must start with Manual Trigger")

    node_names: set[str] = set()
    for node in nodes:
        if not isinstance(node, dict):
            raise ValueError("generated n8n nodes must be objects")
        name = node.get("name")
        node_type = node.get("type")
        if not isinstance(name, str) or not isinstance(node_type, str):
            raise ValueError("generated n8n nodes require string name and type")
        node_names.add(name)
        if node_type not in _ALLOWED_NODE_TYPES:
            raise ValueError(f"generated n8n node type is not allowed: {node_type}")

    missing = _REQUIRED_NODE_NAMES - node_names
    if missing:
        raise ValueError(f"generated n8n workflow is missing required nodes: {sorted(missing)}")
    trigger_types = {
        str(node.get("type"))
        for node in nodes
        if isinstance(node, dict) and str(node.get("type", "")).lower().endswith("trigger")
    }
    if trigger_types != {"n8n-nodes-base.manualTrigger"}:
        raise ValueError("generated n8n workflow may use only Manual Trigger")

    serialized = json.dumps(workflow, sort_keys=True)
    lowered = serialized.lower()
    forbidden_fragments = (
        '"credentials"',
        "http://",
        "https://",
        "webhook",
        "scheduletrigger",
        "cron",
        "__run_id__",
        "__workflow_candidate_id__",
        "__workflow_candidate_version__",
        "__category_key__",
        "__min_evidence_coverage__",
        "__min_confidence_score__",
    )
    for fragment in forbidden_fragments:
        if fragment in lowered:
            raise ValueError(f"generated n8n workflow contains forbidden fragment: {fragment}")


def _replace_tokens(value: JsonValue, replacements: dict[str, JsonValue]) -> JsonValue:
    if isinstance(value, str):
        return replacements.get(value, value)
    if isinstance(value, list):
        return [_replace_tokens(item, replacements) for item in value]
    if isinstance(value, dict):
        return {key: _replace_tokens(item, replacements) for key, item in value.items()}
    return value
