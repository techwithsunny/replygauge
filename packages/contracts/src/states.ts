/** Explicit run-state graph; repeated states are not transitions. */

import { runStates, type RunState } from "./contracts";

export const allowedRunStateTransitions: Readonly<Record<RunState, readonly RunState[]>> = {
  queued: ["running", "failed", "cancelled", "deleting"],
  running: [
    "awaiting_privacy_approval",
    "completed",
    "completed_with_warnings",
    "failed",
    "cancelled",
    "deleting",
  ],
  awaiting_privacy_approval: ["running", "failed", "cancelled", "deleting"],
  completed: ["deleting"],
  completed_with_warnings: ["deleting"],
  failed: ["deleting"],
  cancelled: ["deleting"],
  deleting: [],
};

export class InvalidRunStateTransition extends Error {
  constructor(current: unknown, target: unknown) {
    super(`invalid run-state transition: ${String(current)} -> ${String(target)}`);
    this.name = "InvalidRunStateTransition";
  }
}

export function isRunState(value: unknown): value is RunState {
  return typeof value === "string" && runStates.includes(value as RunState);
}

export function canTransitionRunState(current: unknown, target: unknown): boolean {
  return (
    isRunState(current) &&
    isRunState(target) &&
    allowedRunStateTransitions[current].includes(target)
  );
}

export function assertRunStateTransition(
  current: unknown,
  target: unknown,
): asserts current is RunState {
  if (!canTransitionRunState(current, target)) {
    throw new InvalidRunStateTransition(current, target);
  }
}
