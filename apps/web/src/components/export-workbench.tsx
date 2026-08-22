"use client";

import { useEffect, useMemo, useState } from "react";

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
  const [selectedKind, setSelectedKind] = useState<SampleExportKind>("brief");
  const [artifacts, setArtifacts] = useState<
    Partial<Record<SampleExportKind, SampleExportArtifact>>
  >({});
  const [loadStates, setLoadStates] = useState<Record<SampleExportKind, LoadState>>({
    brief: "idle",
    n8n: "idle",
  });
  const [errorMessage, setErrorMessage] = useState("");
  const [copyState, setCopyState] = useState<"idle" | "copied" | "failed">("idle");
  const [clock, setClock] = useState(() => Date.now());
  const selectedArtifact = artifacts[selectedKind];
  const isExpired = selectedArtifact ? clock >= Date.parse(selectedArtifact.expires_at) : false;

  useEffect(() => {
    if (!selectedArtifact) return;
    const delay = Math.max(0, Date.parse(selectedArtifact.expires_at) - Date.now());
    const timeout = window.setTimeout(() => setClock(Date.now()), delay + 50);
    return () => window.clearTimeout(timeout);
  }, [selectedArtifact]);

  const preparedKinds = useMemo(
    () => exportDefinitions.filter(({ kind }) => artifacts[kind]),
    [artifacts],
  );

  async function prepareExport(kind: SampleExportKind): Promise<void> {
    setSelectedKind(kind);
    setCopyState("idle");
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

  function downloadArtifact(): void {
    if (!selectedArtifact || isExpired) return;
    const blob = new Blob([selectedArtifact.content], { type: selectedArtifact.content_type });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = selectedArtifact.filename;
    anchor.click();
    URL.revokeObjectURL(url);
    void trackLaunchEvent(selectedKind === "brief" ? "brief_exported" : "n8n_exported");
  }

  async function copyChecksum(): Promise<void> {
    if (!selectedArtifact) return;
    try {
      await navigator.clipboard.writeText(selectedArtifact.checksum);
      setCopyState("copied");
    } catch {
      setCopyState("failed");
    }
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
                  <button
                    className="button button-secondary"
                    disabled={state === "loading"}
                    onClick={() => void prepareExport(definition.kind)}
                    type="button"
                  >
                    {state === "loading"
                      ? "Preparing…"
                      : artifacts[definition.kind]
                        ? "Prepare fresh preview"
                        : "Prepare preview"}
                  </button>
                </article>
              );
            })}
          </div>

          {errorMessage ? (
            <p className="export-error" role="alert">
              {errorMessage}
            </p>
          ) : null}

          {selectedArtifact ? (
            <div className="export-preview-shell">
              {preparedKinds.length > 1 ? (
                <div className="export-tabs" aria-label="Prepared export previews">
                  {preparedKinds.map(({ kind, title }) => (
                    <button
                      aria-pressed={selectedKind === kind}
                      key={kind}
                      onClick={() => {
                        setSelectedKind(kind);
                        setCopyState("idle");
                      }}
                      type="button"
                    >
                      {title}
                    </button>
                  ))}
                </div>
              ) : null}

              <header className="export-preview-heading">
                <div>
                  <span className={isExpired ? "export-state expired" : "export-state"}>
                    {isExpired ? "Preview expired" : "Ready for review"}
                  </span>
                  <h3>{selectedArtifact.filename}</h3>
                  <p>
                    Template {selectedArtifact.template_version} · expires{" "}
                    <time dateTime={selectedArtifact.expires_at}>
                      {formatUtc(selectedArtifact.expires_at)}
                    </time>
                  </p>
                </div>
              </header>

              <div className="export-warning" role="note" aria-label="Export warnings">
                <strong>Review required before use</strong>
                <ul>
                  {selectedArtifact.warnings.map((warning) => (
                    <li key={warning}>{warning}</li>
                  ))}
                </ul>
              </div>

              <div className="export-preview-grid">
                <div className="export-content-preview">
                  <div>
                    <h4>Artifact preview</h4>
                    <span>{selectedArtifact.content_type.split(";")[0]}</span>
                  </div>
                  {isExpired ? (
                    <p className="export-expired-copy">
                      This preview window has ended. Prepare a fresh artifact to inspect or download
                      it.
                    </p>
                  ) : (
                    <pre aria-label={selectedArtifact.export_type + " content preview"}>
                      {selectedArtifact.content}
                    </pre>
                  )}
                </div>

                <aside className="export-verification" aria-labelledby="verification-title">
                  <h4 id="verification-title">Verify and set up</h4>
                  <dl>
                    <div>
                      <dt>Run</dt>
                      <dd>{shortIdentifier(selectedArtifact.run_id)}</dd>
                    </div>
                    <div>
                      <dt>Generated</dt>
                      <dd>{formatUtc(selectedArtifact.created_at)}</dd>
                    </div>
                    <div>
                      <dt>Expiry</dt>
                      <dd>{formatUtc(selectedArtifact.expires_at)}</dd>
                    </div>
                  </dl>
                  <div className="checksum-block">
                    <span>SHA-256 checksum</span>
                    <code>{selectedArtifact.checksum}</code>
                    <button
                      className="text-button"
                      onClick={() => void copyChecksum()}
                      type="button"
                    >
                      {copyState === "copied"
                        ? "Checksum copied"
                        : copyState === "failed"
                          ? "Copy unavailable"
                          : "Copy checksum"}
                    </button>
                  </div>
                  <ol className="export-setup-list">
                    {selectedArtifact.setup_instructions.map((instruction) => (
                      <li key={instruction}>{instruction}</li>
                    ))}
                  </ol>
                </aside>
              </div>

              <footer className="export-download-bar">
                <div>
                  <strong>When your review is complete</strong>
                  <span>Confirm the warnings, artifact content, checksum, and setup above.</span>
                </div>
                <button
                  className="button button-primary"
                  disabled={isExpired}
                  onClick={downloadArtifact}
                  type="button"
                >
                  {isExpired ? "Prepare again to download" : "Download file"}
                </button>
              </footer>
            </div>
          ) : (
            <div className="export-empty-state" role="status">
              <strong>No export prepared.</strong>
              <span>
                These files are optional outputs. Nothing downloads until you choose a format and
                confirm the download.
              </span>
            </div>
          )}
        </div>
      </details>
    </section>
  );
}

function formatUtc(value: string): string {
  return new Date(value).toISOString().replace("T", " ").replace(".000Z", " UTC");
}

function shortIdentifier(value: string): string {
  return value.length > 18 ? `${value.slice(0, 8)}…${value.slice(-6)}` : value;
}
