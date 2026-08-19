"""Generate and verify the pinned n8n import artifact."""

import argparse
import json
from pathlib import Path
from typing import Any

from resolvelab_api.evaluation import InProcessEvaluationRunner, SampleRunRequest
from resolvelab_api.n8n_export import generate_n8n_workflow, validate_n8n_workflow

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = REPOSITORY_ROOT / "fixtures" / "exports" / "n8n" / "v1" / "contract.json"


def generate(output: Path) -> None:
    report = InProcessEvaluationRunner(REPOSITORY_ROOT).run_sample(SampleRunRequest())
    export = generate_n8n_workflow(report)
    workflow = json.loads(export.workflow_json)
    _validate_against_fixture(workflow)
    output.write_text(export.workflow_json, encoding="utf-8")


def validate_round_trip(path: Path) -> None:
    exported: Any = json.loads(path.read_text(encoding="utf-8"))
    workflows = exported if isinstance(exported, list) else [exported]
    if len(workflows) != 1 or not isinstance(workflows[0], dict):
        raise ValueError("n8n round trip must export exactly one workflow")
    workflow = workflows[0]
    validate_n8n_workflow(workflow)
    _validate_against_fixture(workflow)


def _validate_against_fixture(workflow: dict[str, Any]) -> None:
    contract = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    actual_nodes = [
        {
            "name": node["name"],
            "type": node["type"],
            "typeVersion": node["typeVersion"],
        }
        for node in workflow["nodes"]
    ]
    if actual_nodes != contract["nodes"]:
        raise ValueError("generated n8n nodes differ from the pinned fixture")
    connections = json.dumps(workflow["connections"], sort_keys=True)
    for branch in contract["requiredBranches"]:
        if branch not in connections:
            raise ValueError(f"generated n8n workflow is missing the {branch} branch")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=("generate", "validate-round-trip"))
    parser.add_argument("path", type=Path)
    arguments = parser.parse_args()
    if arguments.operation == "generate":
        generate(arguments.path)
    else:
        validate_round_trip(arguments.path)


if __name__ == "__main__":
    main()
