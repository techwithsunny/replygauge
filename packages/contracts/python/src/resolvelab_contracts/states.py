"""Run-state transition rules shared by API and orchestration adapters."""

from __future__ import annotations

from types import MappingProxyType
from typing import Final

from .models import RunState

ALLOWED_RUN_STATE_TRANSITIONS: Final = MappingProxyType(
    {
        RunState.QUEUED: frozenset(
            {RunState.RUNNING, RunState.FAILED, RunState.CANCELLED, RunState.DELETING}
        ),
        RunState.RUNNING: frozenset(
            {
                RunState.AWAITING_PRIVACY_APPROVAL,
                RunState.COMPLETED,
                RunState.COMPLETED_WITH_WARNINGS,
                RunState.FAILED,
                RunState.CANCELLED,
                RunState.DELETING,
            }
        ),
        RunState.AWAITING_PRIVACY_APPROVAL: frozenset(
            {RunState.RUNNING, RunState.FAILED, RunState.CANCELLED, RunState.DELETING}
        ),
        RunState.COMPLETED: frozenset({RunState.DELETING}),
        RunState.COMPLETED_WITH_WARNINGS: frozenset({RunState.DELETING}),
        RunState.FAILED: frozenset({RunState.DELETING}),
        RunState.CANCELLED: frozenset({RunState.DELETING}),
        RunState.DELETING: frozenset(),
    }
)


class InvalidRunStateTransition(ValueError):
    """Raised when a run attempts a transition outside the state graph."""


def can_transition_run_state(current: RunState | str, target: RunState | str) -> bool:
    """Return whether the transition is in the explicit state graph."""

    try:
        current_state = RunState(current)
        target_state = RunState(target)
    except ValueError:
        return False
    return target_state in ALLOWED_RUN_STATE_TRANSITIONS[current_state]


def assert_run_state_transition(current: RunState | str, target: RunState | str) -> None:
    """Raise a stable domain error when a transition is invalid."""

    if not can_transition_run_state(current, target):
        raise InvalidRunStateTransition(f"invalid run-state transition: {current!s} -> {target!s}")
