import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { FailureLabResult } from "../src/components/failure-lab";
import { isFailureLabReport } from "../src/lib/failure-lab";

const report = {
  contract_version: "1.0.0",
  simulation_id: "3d5a1c0a-fab7-5b70-a141-0ecb742b4bb5",
  scenario: "worker_termination",
  injected: true,
  synthetic_only: true,
  label: "Worker termination",
  summary: "Temporal resumes from a persisted claim.",
  expected_terminal_state: "completed",
  trace: [
    {
      sequence: 1,
      activity_name: "evaluate_replies",
      attempt: 1,
      status: "retrying",
      delay_after_ms: 1000,
      error_class: "WorkerTerminated",
      outcome: "retry_scheduled",
      fallback: "none",
    },
    {
      sequence: 2,
      activity_name: "evaluate_replies",
      attempt: 2,
      status: "succeeded",
      delay_after_ms: 0,
      error_class: null,
      outcome: "resumed_without_duplicate",
      fallback: "resume",
    },
  ],
} as const;

describe("failure lab", () => {
  it("validates the closed public failure contract", () => {
    expect(isFailureLabReport(report)).toBe(true);
    expect(
      isFailureLabReport({ ...report, raw_ticket_text: "synthetic-canary@example.test" }),
    ).toBe(false);
  });

  it("shows attempts, delay, fallback, and terminal outcome", () => {
    const html = renderToStaticMarkup(<FailureLabResult report={report} />);

    expect(html).toContain("injected trace");
    expect(html).toContain("Attempt 1 · Retrying");
    expect(html).toContain("retry after 1000 ms");
    expect(html).toContain("Attempt 2 · Succeeded");
    expect(html).toContain("Resume");
    expect(html).toContain("Completed");
    expect(html).not.toContain("synthetic-canary@example.test");
  });
});
