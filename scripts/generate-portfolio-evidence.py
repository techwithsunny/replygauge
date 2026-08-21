#!/usr/bin/env python3
"""Generate aggregate-only portfolio evidence from ResolveLab's synthetic contracts."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
for source_path in (
    REPOSITORY_ROOT / "services/api/src",
    REPOSITORY_ROOT / "services/worker/src",
    REPOSITORY_ROOT / "packages/contracts/python/src",
):
    sys.path.insert(0, str(source_path))

from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest  # noqa: E402
from resolvelab_api.implementation_brief import generate_implementation_brief  # noqa: E402


def render_public_regression_summary(report: Any, snapshot: dict[str, Any]) -> str:
    """Render the public synthetic regression ledger without ticket-level data."""

    metrics = {metric.name: metric for metric in report.metrics}
    baseline = snapshot["baseline"]
    candidate = snapshot["candidate"]
    sweep = snapshot["threshold_sweep"]

    lines = [
        "# ResolveLab public regression summary",
        "",
        "> Synthetic evidence only. These deterministic results are not a production benchmark,",
        "> customer result, or promise of live deflection.",
        "",
        "## Reproducibility ledger",
        "",
        "| Field | Value |",
        "| --- | --- |",
        f"| Fixture version | `{report.fixture_version}` |",
        f"| Dataset SHA-256 | `{report.run.configuration.dataset_hash}` |",
        f"| Split seed | `{report.run.configuration.split_seed}` |",
        f"| Runner revision | `{report.run.configuration.code_revision}` |",
        f"| Methodology version | `{report.methodology_version}` |",
        f"| Model configuration | `{report.run.configuration.model_configuration_id}` |",
        f"| Threshold configuration | `{report.run.configuration.threshold_configuration_id}` |",
        f"| Model calls | `{report.disclosure.model_calls}` |",
        "",
        "## Anonymous 300-ticket sample",
        "",
        (
            f"The public path uses {report.dataset.row_count} generated tickets with a stratified "
            f"{report.split.train}/{report.split.validation}/{report.split.test} "
            "train/validation/test split."
        ),
        "",
        "| Metric | Value | Status | Sample size | Interpretation |",
        "| --- | ---: | --- | ---: | --- |",
    ]
    for name in (
        "projected_deflection",
        "human_review_rate",
        "quality",
        "cost",
        "latency",
    ):
        metric = metrics[name]
        lines.append(
            "| "
            f"`{metric.name}` | {_format_value(metric.value, metric.unit.value)} | "
            f"`{metric.status.value}` | {metric.sample_size} | {metric.formula} |"
        )

    lines.extend(
        [
            "",
            (
                "The product how-to candidate is evaluated on "
                f"{report.candidate_score.evaluated_tickets} held-out tickets. Evidence coverage "
                f"and safe-decision accuracy are both "
                f"{_percent(report.candidate_score.evidence_coverage)} in this synthetic subset."
            ),
            "",
            "## Held-out evaluator: baseline versus gated candidate",
            "",
            (
                f"Source fixture: `{snapshot['fixture_name']}` ({snapshot['sample_size']} cases). "
                f"{snapshot['disclosure']}"
            ),
            "",
            "| Metric | Human-only baseline | Gated candidate |",
            "| --- | ---: | ---: |",
            (
                "| Projected deflection | "
                f"{_percent(baseline['projected_deflection'])} | "
                f"{_percent(candidate['projected_deflection'])} |"
            ),
            (
                "| Human-review rate | "
                f"{_percent(baseline['human_review_rate'])} | "
                f"{_percent(candidate['human_review_rate'])} |"
            ),
            (
                "| Quality | "
                f"{_optional_percent(baseline['quality'])} | "
                f"{_optional_percent(candidate['quality'])} |"
            ),
            (
                "| Cost per evaluated ticket | "
                f"{_currency(baseline['cost_per_evaluated_ticket_usd'])} | "
                f"{_currency(candidate['cost_per_evaluated_ticket_usd'])} |"
            ),
            (
                "| Cost per projected resolved ticket | "
                f"{_optional_currency(baseline['cost_per_projected_resolved_ticket_usd'])} | "
                f"{_optional_currency(candidate['cost_per_projected_resolved_ticket_usd'])} |"
            ),
            (
                "| Per-ticket p95 latency | "
                f"{_milliseconds(baseline['per_ticket_p95_latency_ms'])} | "
                f"{_milliseconds(candidate['per_ticket_p95_latency_ms'])} |"
            ),
            "",
            (
                f"Routing accuracy is {_percent(snapshot['routing']['accuracy'])}; macro F1 is "
                f"approximately `{snapshot['routing']['macro_f1']}`. Reply human review is "
                f"{_percent(snapshot['reply']['human_review_rate'])} and abstention is "
                f"{_percent(snapshot['reply']['abstention_rate'])}."
            ),
            "",
            "### Threshold coverage",
            "",
            "| Confidence threshold | Automation coverage |",
            "| ---: | ---: |",
            *[
                f"| `{item['confidence_threshold']:.2f}` | "
                f"{_percent(item['automation_coverage'])} |"
                for item in sweep
            ],
            "",
            (
                "At the strictest threshold, coverage becomes 0% and quality becomes unavailable; "
                "ResolveLab does not turn missing quality evidence into a zero score."
            ),
            "",
            "## Verification",
            "",
            (
                "The executable assertions live in "
                "[`services/api/tests/test_held_out_evaluation.py`](../../services/api/tests/"
                "test_held_out_evaluation.py). The anonymous sample contract is verified in "
                "[`services/api/tests/test_sample_evaluation.py`](../../services/api/tests/"
                "test_sample_evaluation.py)."
            ),
            "",
            "Regenerate this document and the sample brief with:",
            "",
            "```bash",
            "pnpm run evidence:generate",
            "```",
            "",
        ]
    )
    return "\n".join(lines)


def generate(output_dir: Path) -> tuple[Path, Path]:
    """Write the two deterministic text artifacts and return their paths."""

    report = InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest())
    brief = generate_implementation_brief(report)
    snapshot = json.loads(
        (REPOSITORY_ROOT / "fixtures/evidence/v1/held-out-regression.json").read_text(
            encoding="utf-8"
        )
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    brief_path = output_dir / "sample-implementation-brief.md"
    regression_path = output_dir / "public-regression-summary.md"
    brief_path.write_text(brief.markdown, encoding="utf-8")
    regression_path.write_text(render_public_regression_summary(report, snapshot), encoding="utf-8")
    return brief_path, regression_path


def _percent(value: float) -> str:
    return f"{value * 100:.0f}%"


def _optional_percent(value: float | None) -> str:
    return "Unavailable" if value is None else _percent(value)


def _currency(value: float) -> str:
    return f"${value:.2f}"


def _optional_currency(value: float | None) -> str:
    return "Unavailable" if value is None else _currency(value)


def _milliseconds(value: float) -> str:
    return f"{value:.0f} ms"


def _format_value(value: float | None, unit: str) -> str:
    if value is None:
        return "Unavailable"
    if unit in {"ratio", "score"}:
        return _percent(value)
    if unit == "usd":
        return _currency(value)
    if unit == "milliseconds":
        return _milliseconds(value)
    return str(value)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPOSITORY_ROOT / "docs/evidence",
        help="Destination for generated Markdown evidence.",
    )
    args = parser.parse_args()
    for path in generate(args.output_dir):
        print(path.relative_to(REPOSITORY_ROOT) if path.is_relative_to(REPOSITORY_ROOT) else path)


if __name__ == "__main__":
    main()
