from __future__ import annotations

import json
from pathlib import Path

import pytest
from resolvelab_contracts import (
    InvalidRunStateTransition,
    assert_run_state_transition,
    can_transition_run_state,
)

FIXTURE_PATH = (
    Path(__file__).resolve().parents[4]
    / "fixtures"
    / "contracts"
    / "v1"
    / "run-state-transitions.json"
)
TRANSITIONS = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


@pytest.mark.parametrize(("current", "target"), TRANSITIONS["valid"])
def test_valid_run_state_transitions(current: str, target: str) -> None:
    assert can_transition_run_state(current, target)
    assert_run_state_transition(current, target)


@pytest.mark.parametrize(("current", "target"), TRANSITIONS["invalid"])
def test_invalid_run_state_transitions(current: str, target: str) -> None:
    assert not can_transition_run_state(current, target)
    with pytest.raises(InvalidRunStateTransition):
        assert_run_state_transition(current, target)
