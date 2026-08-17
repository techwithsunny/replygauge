import { describe, expect, it } from "vitest";

import { InvalidRunStateTransition, assertRunStateTransition, canTransitionRunState } from "../src";
import { readTransitionFixture } from "./fixtures";

const transitions = readTransitionFixture();

describe("run-state transitions", () => {
  it.each(transitions.valid)("accepts %s -> %s", (current, target) => {
    expect(canTransitionRunState(current, target)).toBe(true);
    expect(() => assertRunStateTransition(current, target)).not.toThrow();
  });

  it.each(transitions.invalid)("rejects %s -> %s", (current, target) => {
    expect(canTransitionRunState(current, target)).toBe(false);
    expect(() => assertRunStateTransition(current, target)).toThrow(InvalidRunStateTransition);
  });
});
