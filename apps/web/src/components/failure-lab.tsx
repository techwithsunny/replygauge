"use client";

import { useState } from "react";

import {
  failureScenarios,
  isFailureLabReport,
  type FailureLabReport,
  type FailureScenario,
} from "../lib/failure-lab";

const scenarioLabels: Record<FailureScenario, string> = {
  dependency_unavailable: "Dependency unavailable",
  malformed_json: "Malformed JSON",
  timeout: "Timeout",
  rate_limit: "Rate limit",
  insufficient_confidence: "Low confidence",
  storage_error: "Storage error",
  worker_termination: "Worker termination",
};

function humanize(value: string): string {
  return value
    .split("_")
    .map((part) => `${part.charAt(0).toUpperCase()}${part.slice(1)}`)
    .join(" ");
}

export function FailureLab() {
  const [selected, setSelected] = useState<FailureScenario>("worker_termination");
  const [report, setReport] = useState<FailureLabReport | null>(null);
  const [state, setState] = useState<"idle" | "running" | "failed">("idle");

  async function runScenario(): Promise<void> {
    setState("running");
    setReport(null);
    try {
      const response = await fetch(`/api/sample/failure-scenarios/${selected}`, {
        method: "POST",
      });
      const payload: unknown = await response.json();
      if (!response.ok || !isFailureLabReport(payload)) throw new Error();
      setReport(payload);
      setState("idle");
    } catch {
      setState("failed");
    }
  }

  return (
    <section className="failure-lab" aria-labelledby="failure-lab-title">
      <header>
        <div>
          <span className="data-label">Synthetic reliability lab</span>
          <h2 id="failure-lab-title">See the fallback before trusting the happy path.</h2>
          <p>
            These simulations use no uploaded data, provider call, or live dependency. They show the
            exact bounded retry and terminal policy ReplyGauge expects under failure.
          </p>
        </div>
        <span className="injected-badge">Injected failure</span>
      </header>
      <div className="failure-lab-controls">
        <label htmlFor="failure-scenario">Failure scenario</label>
        <select
          id="failure-scenario"
          onChange={(event) => {
            setSelected(event.target.value as FailureScenario);
            setReport(null);
            setState("idle");
          }}
          value={selected}
        >
          {failureScenarios.map((scenario) => (
            <option key={scenario} value={scenario}>
              {scenarioLabels[scenario]}
            </option>
          ))}
        </select>
        <button
          className="button button-secondary"
          disabled={state === "running"}
          onClick={() => void runScenario()}
          type="button"
        >
          {state === "running" ? "Injecting…" : "Run safe simulation"}
        </button>
      </div>
      {state === "failed" ? (
        <p className="failure-lab-error" role="alert">
          The local simulation service did not respond. No external system was contacted.
        </p>
      ) : null}
      {report ? <FailureLabResult report={report} /> : null}
    </section>
  );
}

export function FailureLabResult({ report }: { readonly report: FailureLabReport }) {
  return (
    <div className="failure-lab-result" role="status">
      <div className="failure-outcome">
        <span>{report.label}</span>
        <strong>{humanize(report.expected_terminal_state)}</strong>
        <p>{report.summary}</p>
      </div>
      <ol className="failure-trace" aria-label={`${report.label} injected trace`}>
        {report.trace.map((step) => (
          <li key={`${step.sequence}-${step.attempt}`}>
            <span className={`failure-trace-marker failure-trace-${step.status}`} />
            <div>
              <strong>
                Attempt {step.attempt} · {humanize(step.status)}
              </strong>
              <span>{humanize(step.activity_name)}</span>
              <small>
                {step.error_class ?? humanize(step.outcome)}
                {step.delay_after_ms ? ` · retry after ${step.delay_after_ms} ms` : ""}
                {step.fallback !== "none" ? ` · ${humanize(step.fallback)}` : ""}
              </small>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
