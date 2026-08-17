from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import pytest
from pydantic import ValidationError
from resolvelab_contracts import CONTRACT_MODELS, ContractName, validate_contract

FIXTURE_ROOT = Path(__file__).resolve().parents[4] / "fixtures" / "contracts" / "v1"


def load_json(relative_path: str) -> Any:
    return json.loads((FIXTURE_ROOT / relative_path).read_text(encoding="utf-8"))


MANIFEST = load_json("manifest.json")
CASES = MANIFEST["cases"]


@pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
def test_python_models_match_golden_contract_expectations(case: dict[str, str]) -> None:
    payload = load_json(case["path"])
    contract_name = cast(ContractName, case["contract"])

    if case["expect"] == "valid":
        validate_contract(contract_name, payload)
        return

    with pytest.raises(ValidationError):
        validate_contract(contract_name, payload)


@pytest.mark.parametrize("name,model", CONTRACT_MODELS.items())
def test_top_level_contracts_forbid_unknown_fields(name: str, model: type[Any]) -> None:
    schema = model.model_json_schema()
    assert schema["additionalProperties"] is False, name
