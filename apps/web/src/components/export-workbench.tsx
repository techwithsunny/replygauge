"use client";

import { useEffect, useState } from "react";

import {
  isSampleExportArtifact,
  type SampleExportArtifact,
  type SampleExportKind,
} from "../lib/exports";
import { trackLaunchEvent } from "../lib/launch-events";

interface ExportDefinition {
  readonly kind: SampleExportKind;
  readonly title: string;
  readonly format: string;
  readonly description: string;
  readonly boundary: string;
}

const exportDefinitions: readonly ExportDefinition[] = [
  {
    kind: "brief",
    title: "Implementation brief",
    format: "Markdown · aggregate only",
    description:
      "A decision-ready record of the recommendation, ranked categories, pilot workflow, metrics, assumptions, controls, rollout, and risks.",
    boundary: "No ticket text or ticket examples",
  },
  {
    kind: "n8n",
    title: "n8n pilot template",
    format: "JSON · n8n 2.33.1",
    description:
      "An import-tested workflow map with visible validation, redaction, evidence, confidence, approval, and terminal branches.",
    boundary: "Inactive, manual-only, and credential-free",
  },
];

type LoadState = "idle" | "loading" | "ready" | "failed";

export function ExportWorkbench({ runId }: { readonly runId: string }) {
  const [artifacts, setArtifacts] = useState<
    Partial<Record<SampleExportKind, SampleExportArtifact>>
  >({});
  const [loadStates, setLoadStates] = useState<Record<SampleExportKind, LoadState>>({
    brief: "idle",
    n8n: "idle",
  });
  const [errorMessage, setErrorMessage] = useState("");
  const [clock, setClock] = useState(() => Date.now());

  useEffect(() => {
    const nextExpiry = Object.values(artifacts)
      .map((artifact) => Date.parse(artifact.expires_at))
      .filter((expiry) => expiry > Date.now())
      .sort((left, right) => left - right)[0];
    if (!nextExpiry) return;
    const delay = Math.max(0, nextExpiry - Date.now());
    const timeout = window.setTimeout(() => setClock(Date.now()), delay + 50);
    return () => window.clearTimeout(timeout);
  }, [artifacts]);

  async function prepareExport(kind: SampleExportKind): Promise<void> {
    setErrorMessage("");
    setLoadStates((current) => ({ ...current, [kind]: "loading" }));
    try {
      const response = await fetch(`/api/sample/exports/${kind}`, {
        body: "{}",
        headers: { "content-type": "application/json" },
        method: "POST",
      });
      const payload: unknown = await response.json();
      if (!response.ok || !isSampleExportArtifact(payload) || payload.run_id !== runId) {
        throw new Error("invalid export response");
      }
      setArtifacts((current) => ({ ...current, [kind]: payload }));
      setLoadStates((current) => ({ ...current, [kind]: "ready" }));
      setClock(Date.parse(payload.created_at));
    } catch {
      setLoadStates((current) => ({ ...current, [kind]: "failed" }));
      setErrorMessage(
        "ReplyGauge could not prepare this export. The sample data remains unchanged; retry when the local API is available.",
      );
    }
  }

  function downloadArtifact(kind: SampleExportKind): void {
    const artifact = artifacts[kind];
    if (!artifact || clock >= Date.parse(artifact.expires_at)) return;
    const blob = new Blob([artifact.content], { type: artifact.content_type });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = artifact.filename;
    anchor.click();
    URL.revokeObjectURL(url);
    void trackLaunchEvent(kind === "brief" ? "brief_exported" : "n8n_exported");
  }

  return (
    <section className="report-section export-workbench" aria-labelledby="exports-title">
      <div className="report-section-heading export-heading">
        <div>
          <h2 id="exports-title">Optional implementation files.</h2>
        </div>
        <p>
          These are outputs from the completed analysis—not files you need to upload. Open this
          section only if you want a written brief or an inactive n8n workflow template.
        </p>
      </div>

      <details className="export-disclosure">
        <summary>
          <span>
            <strong>Open optional technical exports</strong>
            <small>Markdown brief and inactive n8n JSON</small>
          </span>
          <span className="export-disclosure-action">Show files</span>
        </summary>
        <div className="export-disclosure-body">
          <div className="export-ledger" aria-label="Available sample exports">
            {exportDefinitions.map((definition) => {
              const state = loadStates[definition.kind];
              const artifact = artifacts[definition.kind];
              const isExpired = artifact ? clock >= Date.parse(artifact.expires_at) : false;
              return (
                <article className="export-ledger-row" key={definition.kind}>
                  <div className="export-ledger-title">
                    <h3>{definition.title}</h3>
                    <span>{definition.format}</span>
                  </div>
                  <p>{definition.description}</p>
                  <div className="export-boundary">
                    <span>Safety boundary</span>
                    <strong>{definition.boundary}</strong>
                  </div>
                  <div className="export-row-actions">
                    <button
                      className="button button-secondary"
                      disabled={state === "loading"}
                      onClick={() => void prepareExport(definition.kind)}
                      type="button"
                    >
                      {state === "loading"
                        ? "Preparing…"
                        : artifact
                          ? "Prepare fresh file"
                          : "Prepare file"}
                    </button>
                    {artifact ? (
                      <button
                        className="button button-primary"
                        disabled={isExpired}
                        onClick={() => downloadArtifact(definition.kind)}
                        type="button"
                      >
                        {isExpired ? "Prepare again" : `Download ${definition.title}`}
                      </button>
                    ) : null}
                  </div>
                  {artifact ? (
                    <div className="export-ready-panel" role="status">
                      <div>
                        <span className={isExpired ? "export-state expired" : "export-state"}>
                          {isExpired ? "File expired" : "Ready to download"}
                        </span>
                        <strong>{artifact.filename}</strong>
                      </div>
                      <p>
                        The technical contents stay out of the product screen. Download only if you
                        want to inspect this optional implementation file.
                      </p>
                      <details>
                        <summary>Review file warnings</summary>
                        <ul>
                          {artifact.warnings.map((warning) => (
                            <li key={warning}>{warning}</li>
                          ))}
                        </ul>
                      </details>
                    </div>
                  ) : null}
                </article>
              );
            })}
          </div>

          {errorMessage ? (
            <p className="export-error" role="alert">
              {errorMessage}
            </p>
          ) : null}

          <div className="export-empty-state" role="note">
            <strong>No source code is exposed here.</strong>
            <span>
              ReplyGauge generates optional, synthetic-only files on request and downloads them
              without rendering raw JSON or Markdown in the application.
            </span>
          </div>
        </div>
      </details>
    </section>
  );
}
