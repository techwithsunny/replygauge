"""Deterministic, privacy-safe Markdown implementation briefs."""

import hashlib
import json
from typing import Literal

from pydantic import Field

from .evaluation.models import SampleEvaluationReport, StrictApiModel

BRIEF_TEMPLATE_VERSION: Literal["1.0.0"] = "1.0.0"


class ImplementationBriefExport(StrictApiModel):
    """In-memory WP-6.1 export; persistence and download lifecycle arrive in WP-6.3."""

    contract_version: Literal["1.0.0"] = "1.0.0"
    export_type: Literal["implementation_brief_markdown"] = "implementation_brief_markdown"
    template_version: Literal["1.0.0"] = BRIEF_TEMPLATE_VERSION
    run_id: str
    filename: str
    content_type: Literal["text/markdown; charset=utf-8"] = "text/markdown; charset=utf-8"
    checksum: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    contains_ticket_examples: Literal[False] = False
    markdown: str


def generate_implementation_brief(report: SampleEvaluationReport) -> ImplementationBriefExport:
    """Render a byte-stable brief using aggregate and redacted-safe report fields only."""

    run = report.run
    configuration = run.configuration
    candidate = report.workflow_candidate
    prompt_versions = (
        ", ".join(
            f"{_inline(item.purpose)}@{_inline(item.version)}"
            for item in configuration.prompt_versions
        )
        or "None (deterministic baseline; zero model calls)"
    )

    lines = [
        "# ReplyGauge implementation brief",
        "",
        "> Aggregate-only export. No ticket text or ticket examples are included.",
        "",
        "## Executive recommendation",
        "",
        _inline(candidate.summary),
        "",
        (
            "Proceed only as a bounded, human-observed pilot. The held-out candidate "
            f"assessment is **{'passed' if report.candidate_score.passed else 'not passed'}** "
            "under the recorded configuration; this synthetic result is not production proof."
        ),
        "",
        "## Identifier ledger",
        "",
        "| Identifier | Value |",
        "| --- | --- |",
        f"| Run ID | `{_code(run.run_id)}` |",
        f"| Dataset ID | `{_code(report.dataset.dataset_id)}` |",
        f"| Dataset SHA-256 | `{_code(configuration.dataset_hash)}` |",
        f"| Split seed | `{configuration.split_seed}` |",
        f"| Code revision | `{_code(configuration.code_revision)}` |",
        f"| Run configuration version | `{_code(configuration.configuration_version)}` |",
        f"| Prompt versions | {_cell(prompt_versions)} |",
        f"| Model configuration ID | `{_code(configuration.model_configuration_id)}` |",
        f"| Threshold configuration ID | `{_code(configuration.threshold_configuration_id)}` |",
        f"| Workflow candidate ID | `{_code(candidate.workflow_candidate_id)}` |",
        f"| Workflow candidate version | `{_code(candidate.version)}` |",
        f"| Fixture version | `{_code(report.fixture_version)}` |",
        f"| Methodology version | `{_code(report.methodology_version)}` |",
        f"| Brief template version | `{BRIEF_TEMPLATE_VERSION}` |",
        "",
        "## Dataset and method",
        "",
        (
            f"The evaluation uses **{report.dataset.row_count}** synthetic tickets and a "
            f"deterministic stratified split: {report.split.train} train, "
            f"{report.split.validation} validation, and {report.split.test} held-out test tickets."
        ),
        "",
        (
            f"Orchestration: `{_code(report.disclosure.orchestration_mode)}`. Model calls: "
            f"**{report.disclosure.model_calls}**. Timing basis: "
            f"`{_code(report.disclosure.timing_kind)}`."
        ),
        "",
        "## Ranked categories",
        "",
        "| Rank | Category | Tickets | Train | Validation | Test | Treatment | Review | Risks |",
        "| ---: | --- | ---: | ---: | ---: | ---: | --- | --- | --- |",
    ]

    ranked_categories = sorted(
        report.categories,
        key=lambda category: (-category.ticket_count, category.category_key),
    )
    for rank, category in enumerate(ranked_categories, start=1):
        risks = ", ".join(flag.value for flag in category.risk_flags) or "none"
        lines.append(
            "| "
            f"{rank} | {_cell(category.display_name)} | {category.ticket_count} | "
            f"{category.split.train} | {category.split.validation} | {category.split.test} | "
            f"`{_code(category.treatment.value)}` | "
            f"{'mandatory' if category.mandatory_review else 'policy-gated'} | {_cell(risks)} |"
        )

    lines.extend(
        [
            "",
            "## Proposed pilot workflow",
            "",
            f"Treatment: `{_code(candidate.treatment.value)}`.",
            "",
            "| Step | Activity | Required evidence | Timeout (seconds) | Error path | Approval |",
            "| ---: | --- | --- | ---: | --- | --- |",
        ]
    )
    for index, step in enumerate(candidate.steps, start=1):
        evidence = ", ".join(item.value for item in step.required_evidence)
        lines.append(
            "| "
            f"{index} | `{_code(step.activity_name)}` | {_cell(evidence)} | "
            f"{step.timeout_seconds} | `{_code(step.on_error.value)}` | "
            f"{'required' if step.requires_human_approval else 'threshold-gated'} |"
        )

    lines.extend(
        [
            "",
            "### Reasons to test",
            "",
            *[f"- {_inline(reason)}" for reason in candidate.reasons_for_automation],
            "",
            "### Reasons to constrain",
            "",
            *[f"- {_inline(reason)}" for reason in candidate.reasons_against_automation],
            "",
            "## Quality, cost, latency, and review metrics",
            "",
            "Values below reproduce the results API contract without recalculation.",
            "",
            "| Metric | Value | Unit | Status | Sample size | Definition | Formula |",
            "| --- | ---: | --- | --- | ---: | --- | --- |",
        ]
    )
    for metric in report.metrics:
        value = "unavailable" if metric.value is None else json.dumps(metric.value)
        lines.append(
            "| "
            f"`{_code(metric.name)}` | {value} | `{_code(metric.unit.value)}` | "
            f"`{_code(metric.status.value)}` | {metric.sample_size} | "
            f"`{_code(metric.definition_version)}` | {_cell(metric.formula)} |"
        )

    lines.extend(
        [
            "",
            "## Assumptions and limitations",
            "",
            *[f"- {_inline(limitation)}" for limitation in report.disclosure.limitations],
            "- The export contains aggregate results only; no ticket examples are included.",
            "- Production rollout requires a fresh evaluation on privacy-approved data.",
            "",
            "## Reliability controls",
            "",
            (
                "- Evidence gate: minimum coverage "
                f"`{json.dumps(candidate.thresholds.minimum_evidence_coverage)}`."
            ),
            (
                "- Confidence gate: minimum score "
                f"`{json.dumps(candidate.thresholds.minimum_confidence_score)}`."
            ),
            "- Missing evidence, timeout, or validation failure routes to human review.",
            (
                "- Activity timeouts are bounded and the workflow performs no account or billing "
                "action."
            ),
            (
                "- Run, dataset, code, prompt, model, threshold, and workflow identifiers are "
                "pinned above."
            ),
            "",
            "## Rollout plan",
            "",
            "1. Reproduce the offline baseline and review every configuration identifier.",
            "2. Run a shadow evaluation on privacy-approved data with no customer-visible action.",
            "3. Pilot draft suggestions behind mandatory human approval and monitor every metric.",
            (
                "4. Consider restricted automation only after agreed quality, review, cost, and "
                "latency gates pass."
            ),
            (
                "5. Stop and revert to human-only handling if a gate regresses or evidence becomes "
                "unavailable."
            ),
            "",
            "## Risk register",
            "",
            "| Risk | Control | Residual decision |",
            "| --- | --- | --- |",
            (
                "| Synthetic-to-production distribution shift | Re-evaluate on privacy-approved "
                "data and compare held-out metrics | Product owner approval required |"
            ),
            (
                "| Unsupported or stale evidence | Enforce evidence and confidence gates; abstain "
                "to human review | Support owner reviews knowledge freshness |"
            ),
            (
                "| Sensitive or action-taking categories | Keep security, identity, refund, and "
                "billing-dispute risks human controlled | Security and operations approval "
                "required |"
            ),
            (
                "| Cost or latency regression | Enforce the recorded budget and operational gates; "
                "pause on breach | Engineering owner sets production limits |"
            ),
            "",
            "---",
            "",
            "Generated deterministically by ReplyGauge from the recorded results contract.",
            "",
        ]
    )

    markdown = "\n".join(lines)
    checksum = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    return ImplementationBriefExport(
        run_id=run.run_id,
        filename=f"replygauge-implementation-brief-{run.run_id}.md",
        checksum=f"sha256:{checksum}",
        markdown=markdown,
    )


def _inline(value: object) -> str:
    """Keep report-derived text inert in normal Markdown prose."""

    return (
        str(value)
        .replace("\\", "&#92;")
        .replace("`", "&#96;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace("[", "&#91;")
        .replace("]", "&#93;")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _cell(value: object) -> str:
    return _inline(value).replace("|", "&#124;")


def _code(value: object) -> str:
    return _cell(value)
