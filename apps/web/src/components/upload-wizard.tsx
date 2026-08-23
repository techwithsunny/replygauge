"use client";

import { useId, useMemo, useRef, useState } from "react";

import { trackLaunchEvent } from "../lib/launch-events";
import { parsePrivateUploadIntent, uploadPrivateCsv } from "../lib/private-upload";

import {
  CategoryExplorer,
  type CategoryAnalysisReport,
  type OpportunityScoringReport,
  type WorkflowCandidateGenerationReport,
} from "./category-explorer";
import { EvaluationDashboard } from "./evaluation-dashboard";

const maximumBytes = 10 * 1024 * 1024;
const canonicalFields = [
  ["ticket_id", "Ticket ID"],
  ["body", "Ticket body (required)"],
  ["subject", "Subject"],
  ["created_at", "Created at"],
  ["category", "Historical category"],
  ["priority", "Priority"],
  ["status", "Status"],
  ["agent_reply", "Agent reply"],
  ["resolution_text", "Resolution text"],
  ["resolution_minutes", "Resolution minutes"],
  ["csat", "CSAT"],
  ["knowledge_refs", "Knowledge references"],
] as const;

type WizardState =
  | "idle"
  | "loading-sample"
  | "uploading"
  | "validating"
  | "scanning"
  | "approving"
  | "analyzing"
  | "recommending"
  | "deleting"
  | "deleted"
  | "result"
  | "error";

interface ValidationIssue {
  readonly code: string;
  readonly severity: "error" | "warning";
  readonly message: string;
  readonly affected_rows: number;
}

interface ValidationReport {
  readonly dataset_id: string;
  readonly status: "valid" | "invalid";
  readonly observed_size_bytes: number;
  readonly content_hash: string;
  readonly row_count: number;
  readonly column_count: number;
  readonly headers: readonly string[];
  readonly suggested_mapping: Readonly<Record<string, string>>;
  readonly applied_mapping: Readonly<Record<string, string>>;
  readonly reply_evaluation_available: boolean;
  readonly issues: readonly ValidationIssue[];
}

interface PrivacyPreviewExample {
  readonly row_number: number;
  readonly text: string;
}

interface PrivacyScanReport {
  readonly dataset_id: string;
  readonly dataset_hash: string;
  readonly detector_version: string;
  readonly status: "awaiting_approval";
  readonly entity_counts: Readonly<Record<string, number>>;
  readonly examples: readonly PrivacyPreviewExample[];
  readonly warning: string;
}

interface PrivacyApprovalReport {
  readonly dataset_id: string;
  readonly status: "approved";
  readonly approved_at: string;
  readonly approver_user_id: string;
  readonly dataset_hash: string;
  readonly mapping_hash: string;
  readonly redaction_version: string;
}

interface DatasetDeletionReport {
  readonly dataset_id: string;
  readonly status: "deleted";
  readonly completed_at: string;
  readonly raw_object_deleted: boolean;
  readonly primary_storage: "deleted";
  readonly backup_erasure: string;
}

export function uploadFailureMessage(error: unknown): string {
  if (error instanceof TypeError) {
    return "Private storage could not be reached. No file was uploaded. Retry in a moment or check Service status.";
  }
  return error instanceof Error ? error.message : "The upload could not be completed.";
}

export function UploadWizard() {
  const inputId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [state, setState] = useState<WizardState>("idle");
  const [message, setMessage] = useState("");
  const [report, setReport] = useState<ValidationReport | null>(null);
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [privacy, setPrivacy] = useState<PrivacyScanReport | null>(null);
  const [approval, setApproval] = useState<PrivacyApprovalReport | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deletion, setDeletion] = useState<DatasetDeletionReport | null>(null);
  const [analysis, setAnalysis] = useState<CategoryAnalysisReport | null>(null);
  const [scoring, setScoring] = useState<OpportunityScoringReport | null>(null);
  const [generation, setGeneration] = useState<WorkflowCandidateGenerationReport | null>(null);
  const [approvalChecks, setApprovalChecks] = useState({
    mapping: false,
    preview: false,
    residualRisk: false,
  });
  const datasetId = useRef<string | null>(null);
  const idempotencyKey = useRef(`upload-${crypto.randomUUID()}`);

  const canUpload = file !== null && state !== "uploading" && state !== "validating";
  const statusSummary = useMemo(() => {
    if (!report) return null;
    const errors = report.issues.filter((issue) => issue.severity === "error").length;
    const warnings = report.issues.length - errors;
    return `${errors} ${errors === 1 ? "error" : "errors"}, ${warnings} ${warnings === 1 ? "warning" : "warnings"}`;
  }, [report]);

  function chooseFile(selected: File | null) {
    setReport(null);
    setMapping({});
    setPrivacy(null);
    setApproval(null);
    setConfirmDelete(false);
    setDeletion(null);
    setAnalysis(null);
    setScoring(null);
    setGeneration(null);
    setApprovalChecks({ mapping: false, preview: false, residualRisk: false });
    datasetId.current = null;
    idempotencyKey.current = `upload-${crypto.randomUUID()}`;
    setMessage("");
    if (!selected) {
      setFile(null);
      setState("idle");
      return;
    }
    if (!selected.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setState("error");
      setMessage("Choose a file with the .csv extension.");
      return;
    }
    if (selected.size < 1 || selected.size > maximumBytes) {
      setFile(null);
      setState("error");
      setMessage("The CSV must be larger than 0 bytes and no more than 10 MB.");
      return;
    }
    setFile(selected);
    setState("idle");
  }

  async function uploadAndValidate() {
    if (!file) return;
    void trackLaunchEvent("upload_flow_started");
    setState("uploading");
    setMessage("Creating a five-minute private upload window…");
    try {
      const intentResponse = await fetch("/api/private/datasets/upload-url", {
        body: JSON.stringify({
          content_type: "text/csv",
          dataset_name: "Synthetic CSV validation",
          declared_size_bytes: file.size,
        }),
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": idempotencyKey.current,
        },
        method: "POST",
      });
      const intentPayload: unknown = await intentResponse.json();
      const intent = parsePrivateUploadIntent(intentPayload);
      if (!intentResponse.ok || !intent) {
        if (
          intentResponse.status === 403 &&
          typeof intentPayload === "object" &&
          intentPayload !== null &&
          "detail" in intentPayload &&
          intentPayload.detail === "Verify your email before uploading data"
        ) {
          throw new Error("Verify your email from the sign-in message, then retry this upload.");
        }
        if (intentResponse.status === 429) {
          throw new Error("This workspace is sending too many requests. Wait a minute and retry.");
        }
        throw new Error("ReplyGauge could not create a private upload window. Try again.");
      }
      datasetId.current = intent.dataset_id;

      const uploadResponse = await uploadPrivateCsv(intent, file);
      if (!uploadResponse.ok) {
        throw new Error("The private object store rejected the upload. Try again.");
      }

      await validateDataset(intent.dataset_id, {});
    } catch (error) {
      setState("error");
      setMessage(uploadFailureMessage(error));
    }
  }

  async function selectSampleCsv() {
    setState("loading-sample");
    setMessage("Preparing the upload-ready synthetic sample…");
    try {
      const response = await fetch("/sample-data/replygauge-synthetic-tickets.csv", {
        cache: "force-cache",
      });
      if (!response.ok) throw new Error("The sample CSV could not be loaded.");
      const sample = new File([await response.blob()], "replygauge-synthetic-tickets.csv", {
        type: "text/csv",
      });
      chooseFile(sample);
      setMessage("Sample selected. Choose Upload and validate to start the private workflow.");
    } catch {
      setState("error");
      setMessage("The sample CSV could not be loaded. Download it instead and choose the file.");
    }
  }

  async function validateDataset(id: string, columnMapping: Record<string, string>) {
    setState("validating");
    setMessage("Checking encoding, shape, limits, identifiers and mapped fields…");
    const response = await fetch(`/api/private/datasets/${id}/validate`, {
      body: JSON.stringify({ column_mapping: columnMapping }),
      headers: { "Content-Type": "application/json" },
      method: "POST",
    });
    const parsed = parseValidationReport(await response.json());
    if (!response.ok || !parsed) {
      throw new Error("ReplyGauge could not validate the uploaded CSV. Try again.");
    }
    setReport(parsed);
    setPrivacy(null);
    setApproval(null);
    setAnalysis(null);
    setScoring(null);
    setGeneration(null);
    setApprovalChecks({ mapping: false, preview: false, residualRisk: false });
    setMapping({ ...parsed.applied_mapping });
    setState("result");
    void trackLaunchEvent("upload_flow_completed");
    setMessage(
      parsed.status === "valid"
        ? "The file passed structural validation. Analysis remains locked until privacy controls are complete."
        : "The file is private, but it needs corrections before privacy processing can begin.",
    );
  }

  async function scanPrivacy() {
    if (!datasetId.current || report?.status !== "valid") return;
    setState("scanning");
    setMessage("Scanning all cells and storing only redacted ticket rows…");
    try {
      const response = await fetch(`/api/private/datasets/${datasetId.current}/privacy/scan`, {
        body: JSON.stringify({ acknowledge_synthetic_only: true }),
        headers: { "Content-Type": "application/json" },
        method: "POST",
      });
      const parsed = parsePrivacyScanReport(await response.json());
      if (!response.ok || !parsed) {
        throw new Error("ReplyGauge could not complete the privacy scan. Try again.");
      }
      setPrivacy(parsed);
      setApproval(null);
      setApprovalChecks({ mapping: false, preview: false, residualRisk: false });
      setState("result");
      setMessage(
        "Sensitive-data canaries were replaced. Human privacy approval is still required.",
      );
    } catch (error) {
      setState("error");
      setMessage(
        error instanceof Error ? error.message : "The privacy scan could not be completed.",
      );
    }
  }

  async function approvePrivacy() {
    if (!datasetId.current || !privacy) return;
    setState("approving");
    setMessage("Recording approval against the current hashes and detector version…");
    try {
      const response = await fetch(`/api/private/datasets/${datasetId.current}/privacy/approve`, {
        body: JSON.stringify({
          confirm_mapping: approvalChecks.mapping,
          confirm_redacted_preview: approvalChecks.preview,
          accept_residual_risk: approvalChecks.residualRisk,
        }),
        headers: { "Content-Type": "application/json" },
        method: "POST",
      });
      const parsed = parsePrivacyApprovalReport(await response.json());
      if (!response.ok || !parsed) {
        throw new Error(
          "Privacy evidence changed or approval could not be recorded. Rescan and retry.",
        );
      }
      setApproval(parsed);
      setState("result");
      setMessage("Privacy approval recorded for this dataset version.");
    } catch (error) {
      setState("error");
      setMessage(
        error instanceof Error ? error.message : "Privacy approval could not be recorded.",
      );
    }
  }

  async function revalidateMapping() {
    if (!datasetId.current) return;
    try {
      await validateDataset(datasetId.current, mapping);
    } catch (error) {
      setState("error");
      setMessage(error instanceof Error ? error.message : "The mapping could not be validated.");
    }
  }

  async function deleteDataset() {
    if (!datasetId.current) return;
    setState("deleting");
    setMessage("Deleting dataset content from primary storage…");
    try {
      const response = await fetch(`/api/private/datasets/${datasetId.current}`, {
        method: "DELETE",
      });
      const parsed = parseDatasetDeletionReport(await response.json());
      if (!response.ok || !parsed) {
        throw new Error("ReplyGauge could not complete deletion. The retention worker will retry.");
      }
      setDeletion(parsed);
      setFile(null);
      setReport(null);
      setMapping({});
      setPrivacy(null);
      setApproval(null);
      setAnalysis(null);
      setScoring(null);
      setGeneration(null);
      setConfirmDelete(false);
      datasetId.current = null;
      setState("deleted");
      setMessage("Primary data deletion completed.");
      void trackLaunchEvent("delete_completed");
    } catch (error) {
      setState("error");
      setMessage(error instanceof Error ? error.message : "Dataset deletion could not complete.");
    }
  }

  async function discoverCategories() {
    if (!datasetId.current || !approval) return;
    setState("analyzing");
    setMessage("Discovering categories from train tickets and checking stability…");
    try {
      const response = await fetch(
        `/api/private/datasets/${datasetId.current}/categories/discover`,
        {
          body: JSON.stringify({ split_seed: 20_260_817 }),
          headers: { "Content-Type": "application/json" },
          method: "POST",
        },
      );
      const parsed = parseCategoryAnalysisReport(await response.json());
      if (!response.ok || !parsed) {
        throw new Error("ReplyGauge could not complete category discovery. Try again.");
      }
      setAnalysis(parsed);
      setScoring(null);
      setGeneration(null);
      setState("result");
      setMessage("Category discovery completed from the approved redacted dataset.");
    } catch (error) {
      setState("error");
      setMessage(error instanceof Error ? error.message : "Category discovery could not complete.");
    }
  }

  async function buildRecommendations() {
    if (!datasetId.current || !analysis) return;
    setState("recommending");
    setMessage("Scoring visible opportunity components and building typed workflow designs…");
    try {
      let currentScoring = scoring;
      if (!currentScoring) {
        const scoringResponse = await fetch(
          `/api/private/datasets/${datasetId.current}/opportunities/score`,
          {
            body: JSON.stringify({ analysis_id: analysis.analysis_id }),
            headers: { "Content-Type": "application/json" },
            method: "POST",
          },
        );
        currentScoring = parseOpportunityScoringReport(await scoringResponse.json());
        if (!scoringResponse.ok || !currentScoring) {
          throw new Error("ReplyGauge could not score the discovered categories. Try again.");
        }
        setScoring(currentScoring);
      }
      const generationResponse = await fetch(
        `/api/private/datasets/${datasetId.current}/workflow-candidates/generate`,
        {
          body: JSON.stringify({ scoring_id: currentScoring.scoring_id }),
          headers: { "Content-Type": "application/json" },
          method: "POST",
        },
      );
      const parsedGeneration = parseWorkflowCandidateGenerationReport(
        await generationResponse.json(),
      );
      if (!generationResponse.ok || !parsedGeneration) {
        throw new Error("ReplyGauge could not build workflow recommendations. Try again.");
      }
      setGeneration(parsedGeneration);
      setState("result");
      setMessage("Opportunity scoring and workflow recommendations completed.");
    } catch (error) {
      setState("error");
      setMessage(error instanceof Error ? error.message : "Recommendations could not complete.");
    }
  }

  if (deletion) {
    return (
      <section className="deletion-receipt" aria-labelledby="deletion-receipt-title">
        <span className="data-label">Deletion receipt</span>
        <h2 id="deletion-receipt-title">Primary data deleted</h2>
        <p>
          ReplyGauge removed the raw object and redacted ticket rows from primary storage at{" "}
          {new Date(deletion.completed_at).toLocaleString()}.
        </p>
        <dl>
          <div>
            <dt>Primary storage</dt>
            <dd>{deletion.primary_storage}</dd>
          </div>
          <div>
            <dt>Raw object</dt>
            <dd>{deletion.raw_object_deleted ? "deleted" : "retry queued"}</dd>
          </div>
        </dl>
        <p className="deletion-backup-note">{deletion.backup_erasure}</p>
        <a className="button button-primary" href="/workspace">
          Return to workspace
        </a>
      </section>
    );
  }

  return (
    <div className="upload-workbench">
      <section className="upload-guardrail" aria-labelledby="upload-guardrail-title">
        <h2 id="upload-guardrail-title">Use a safe synthetic CSV.</h2>
        <p>
          Private transport, validation, redaction, approval and bounded deletion are enforced. If
          you do not have a test file, download the same 300-ticket dataset used by the built-in
          sample.{" "}
          <a className="text-link" download href="/sample-data/replygauge-synthetic-tickets.csv">
            Download sample CSV
          </a>
          .
        </p>
        <dl>
          <div>
            <dt>File</dt>
            <dd>UTF‑8 CSV, 10 MB maximum</dd>
          </div>
          <div>
            <dt>Shape</dt>
            <dd>100–5,000 rows, up to 50 columns</dd>
          </div>
          <div>
            <dt>Raw deadline</dt>
            <dd>Immediate after redaction; 24-hour hard limit</dd>
          </div>
        </dl>
      </section>

      <section className="upload-stage" aria-labelledby="upload-stage-title">
        <header>
          <h2 id="upload-stage-title">Choose a synthetic support CSV</h2>
          <p>
            The browser uploads directly to private local storage. The API never receives the file
            body.
          </p>
        </header>

        <div className="sample-file-action">
          <div>
            <strong>Need a safe file to test?</strong>
            <span>Use the same 300-ticket synthetic fixture as the public report.</span>
          </div>
          <button
            className="button button-secondary"
            disabled={state === "loading-sample" || state === "uploading" || state === "validating"}
            onClick={() => void selectSampleCsv()}
            type="button"
          >
            {state === "loading-sample" ? "Preparing sample…" : "Use sample CSV"}
          </button>
        </div>

        <label className="file-field" htmlFor={inputId}>
          <span>Choose CSV file</span>
          <input
            id={inputId}
            accept=".csv,text/csv"
            disabled={state === "loading-sample" || state === "uploading" || state === "validating"}
            onChange={(event) => chooseFile(event.target.files?.[0] ?? null)}
            type="file"
          />
          <small>{file ? `${file.name} · ${formatBytes(file.size)}` : "No file selected"}</small>
        </label>

        <div className="upload-action-row">
          <button
            className="button button-primary"
            disabled={!canUpload}
            onClick={uploadAndValidate}
            type="button"
          >
            {state === "uploading" || state === "validating"
              ? "Checking CSV…"
              : "Upload and validate"}
          </button>
          <span aria-live="polite" className="upload-live-status">
            {message}
          </span>
        </div>
      </section>

      {report ? (
        <section className="validation-report" aria-labelledby="validation-report-title">
          <header>
            <div>
              <h2 id="validation-report-title">
                {report.status === "valid" ? "Structure accepted" : "Corrections required"}
              </h2>
              <p>{statusSummary}</p>
            </div>
            <span className={`validation-status validation-status-${report.status}`}>
              {report.status}
            </span>
          </header>

          <dl className="validation-ledger">
            <div>
              <dt>Observed size</dt>
              <dd>{formatBytes(report.observed_size_bytes)}</dd>
            </div>
            <div>
              <dt>Valid rows</dt>
              <dd>{report.row_count}</dd>
            </div>
            <div>
              <dt>Columns</dt>
              <dd>{report.column_count}</dd>
            </div>
            <div>
              <dt>Reply evaluation</dt>
              <dd>{report.reply_evaluation_available ? "Available" : "Unavailable"}</dd>
            </div>
          </dl>

          <div className="mapping-editor">
            <header>
              <h3>Canonical column mapping</h3>
              <p>Map source headers without sending row values through the web application.</p>
            </header>
            <div className="mapping-grid">
              {canonicalFields.map(([field, label]) => (
                <label key={field}>
                  <span>{label}</span>
                  <select
                    disabled={privacy !== null}
                    onChange={(event) => {
                      const value = event.target.value;
                      setMapping((current) => {
                        const next = { ...current };
                        if (value) next[field] = value;
                        else delete next[field];
                        return next;
                      });
                    }}
                    value={mapping[field] ?? ""}
                  >
                    <option value="">Not mapped</option>
                    {report.headers.map((header) => (
                      <option
                        disabled={Object.entries(mapping).some(
                          ([key, value]) => key !== field && value === header,
                        )}
                        key={header}
                        value={header}
                      >
                        {header}
                      </option>
                    ))}
                  </select>
                </label>
              ))}
            </div>
            <button
              className="button button-secondary"
              disabled={state === "validating" || privacy !== null}
              onClick={revalidateMapping}
              type="button"
            >
              Revalidate mapping
            </button>
          </div>

          {report.issues.length ? (
            <ul className="validation-issues" aria-label="Validation findings">
              {report.issues.map((issue) => (
                <li key={`${issue.code}-${issue.severity}`}>
                  <span className={`issue-marker issue-marker-${issue.severity}`}>
                    {issue.severity}
                  </span>
                  <div>
                    <strong>{issue.message}</strong>
                    {issue.affected_rows > 0 ? (
                      <small>{issue.affected_rows} affected rows</small>
                    ) : null}
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="validation-clear">No structural findings.</p>
          )}
          {report.status === "valid" && !privacy ? (
            <div className="privacy-scan-action">
              <div>
                <h3>Run the privacy boundary</h3>
                <p>
                  Scan every cell, replace detected PII and secrets, and persist only redacted
                  ticket rows for the next review step.
                </p>
              </div>
              <button
                className="button button-primary"
                disabled={state === "scanning"}
                onClick={scanPrivacy}
                type="button"
              >
                {state === "scanning" ? "Scanning…" : "Scan and redact"}
              </button>
            </div>
          ) : null}
        </section>
      ) : null}

      {privacy ? (
        <section className="privacy-report" aria-labelledby="privacy-report-title">
          <header>
            <div>
              <span className="data-label">Privacy preview</span>
              <h2 id="privacy-report-title">
                {approval ? "Redaction review approved" : "Redaction review required"}
              </h2>
              <p>{privacy.warning}</p>
            </div>
            <span
              className={`validation-status validation-status-${approval ? "valid" : "invalid"}`}
            >
              {approval ? "Approved" : "Awaiting approval"}
            </span>
          </header>
          <div className="privacy-report-layout">
            <div>
              <h3>Detected entities</h3>
              {Object.keys(privacy.entity_counts).length ? (
                <dl className="privacy-counts">
                  {Object.entries(privacy.entity_counts).map(([entity, count]) => (
                    <div key={entity}>
                      <dt>{entity.replaceAll("_", " ")}</dt>
                      <dd>{count}</dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <p>No configured entity patterns were detected.</p>
              )}
            </div>
            <div>
              <h3>Redacted examples</h3>
              <ol className="redacted-examples">
                {privacy.examples.map((example) => (
                  <li key={example.row_number}>
                    <span>Row {example.row_number}</span>
                    <p>{example.text}</p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
          {approval ? (
            <>
              <div className="privacy-approved" role="status">
                <span className="validation-status validation-status-valid">Approved</span>
                <div>
                  <h3>Privacy approval recorded</h3>
                  <p>
                    Bound to dataset <code>{approval.dataset_hash.slice(0, 12)}…</code>, mapping{" "}
                    <code>{approval.mapping_hash.slice(0, 12)}…</code>, and detector{" "}
                    <code>{approval.redaction_version}</code> at{" "}
                    {new Date(approval.approved_at).toLocaleString()}.
                  </p>
                </div>
              </div>
              <div className="category-analysis-action">
                <div>
                  <h3>Discover repetitive categories</h3>
                  <p>
                    Build a deterministic train/validation/test split, fit the taxonomy on train
                    tickets only, and retain redacted evidence for every category.
                  </p>
                </div>
                <button
                  className="button button-primary"
                  disabled={state === "analyzing" || analysis !== null}
                  onClick={discoverCategories}
                  type="button"
                >
                  {state === "analyzing"
                    ? "Discovering…"
                    : analysis
                      ? "Analysis complete"
                      : "Discover categories"}
                </button>
              </div>
              <div className="dataset-delete-control">
                <div>
                  <h3>Delete this dataset</h3>
                  <p>
                    Remove redacted rows and any remaining primary-storage objects. Content-free
                    audit evidence is retained.
                  </p>
                </div>
                {confirmDelete ? (
                  <div className="dataset-delete-confirm" role="alert">
                    <p>
                      Encrypted backup copies may remain inaccessible until the rolling seven-day
                      restore window expires.
                    </p>
                    <div>
                      <button
                        className="button button-secondary"
                        disabled={state === "deleting"}
                        onClick={() => setConfirmDelete(false)}
                        type="button"
                      >
                        Cancel
                      </button>
                      <button
                        className="button button-danger"
                        disabled={state === "deleting"}
                        onClick={deleteDataset}
                        type="button"
                      >
                        {state === "deleting" ? "Deleting…" : "Permanently delete dataset"}
                      </button>
                    </div>
                  </div>
                ) : (
                  <button
                    className="button button-secondary"
                    onClick={() => {
                      setConfirmDelete(true);
                      void trackLaunchEvent("delete_requested");
                    }}
                    type="button"
                  >
                    Delete dataset now
                  </button>
                )}
              </div>
            </>
          ) : (
            <fieldset className="privacy-approval">
              <legend>Explicit privacy approval</legend>
              <p>Confirm each control. Approval is invalidated if the file or mapping changes.</p>
              <label>
                <input
                  checked={approvalChecks.mapping}
                  onChange={(event) =>
                    setApprovalChecks((current) => ({
                      ...current,
                      mapping: event.target.checked,
                    }))
                  }
                  type="checkbox"
                />
                I reviewed the canonical column mapping.
              </label>
              <label>
                <input
                  checked={approvalChecks.preview}
                  onChange={(event) =>
                    setApprovalChecks((current) => ({
                      ...current,
                      preview: event.target.checked,
                    }))
                  }
                  type="checkbox"
                />
                I reviewed the redacted examples and aggregate counts.
              </label>
              <label>
                <input
                  checked={approvalChecks.residualRisk}
                  onChange={(event) =>
                    setApprovalChecks((current) => ({
                      ...current,
                      residualRisk: event.target.checked,
                    }))
                  }
                  type="checkbox"
                />
                I understand automated detection may miss sensitive data.
              </label>
              <button
                className="button button-primary"
                disabled={
                  state === "approving" ||
                  !approvalChecks.mapping ||
                  !approvalChecks.preview ||
                  !approvalChecks.residualRisk
                }
                onClick={approvePrivacy}
                type="button"
              >
                {state === "approving" ? "Recording approval…" : "Approve privacy review"}
              </button>
            </fieldset>
          )}
          <footer>
            Detector <code>{privacy.detector_version}</code> · Dataset hash{" "}
            <code>{privacy.dataset_hash.slice(0, 12)}…</code>.
            {approval
              ? " Approval is valid for this evidence. The raw upload has already been deleted."
              : " Analysis remains locked until approval is recorded."}
          </footer>
        </section>
      ) : null}

      {analysis ? (
        <CategoryExplorer
          analysis={analysis}
          generation={generation}
          isBuilding={state === "recommending"}
          key={scoring?.scoring_id ?? analysis.analysis_id}
          onBuildRecommendations={buildRecommendations}
          scoring={scoring}
        />
      ) : null}

      {generation && datasetId.current ? (
        <EvaluationDashboard
          datasetId={datasetId.current}
          generationId={generation.generation_id}
          key={generation.generation_id}
        />
      ) : null}
    </div>
  );
}

function formatBytes(value: number): string {
  if (value < 1_024) return `${value} B`;
  return `${(value / 1_024).toFixed(value < 10_240 ? 1 : 0)} KB`;
}

function parseValidationReport(value: unknown): ValidationReport | null {
  if (!isRecord(value) || (value.status !== "valid" && value.status !== "invalid")) return null;
  if (
    typeof value.dataset_id !== "string" ||
    typeof value.observed_size_bytes !== "number" ||
    typeof value.content_hash !== "string" ||
    typeof value.row_count !== "number" ||
    typeof value.column_count !== "number" ||
    !Array.isArray(value.headers) ||
    !value.headers.every((item) => typeof item === "string") ||
    !isStringRecord(value.suggested_mapping) ||
    !isStringRecord(value.applied_mapping) ||
    typeof value.reply_evaluation_available !== "boolean" ||
    !Array.isArray(value.issues) ||
    !value.issues.every(isValidationIssue)
  ) {
    return null;
  }
  return value as unknown as ValidationReport;
}

function parsePrivacyScanReport(value: unknown): PrivacyScanReport | null {
  if (!isRecord(value) || value.status !== "awaiting_approval") return null;
  if (
    typeof value.dataset_id !== "string" ||
    typeof value.dataset_hash !== "string" ||
    typeof value.detector_version !== "string" ||
    typeof value.warning !== "string" ||
    !isNumberRecord(value.entity_counts) ||
    !Array.isArray(value.examples) ||
    !value.examples.every(
      (example) =>
        isRecord(example) &&
        typeof example.row_number === "number" &&
        typeof example.text === "string",
    )
  ) {
    return null;
  }
  return value as unknown as PrivacyScanReport;
}

function parsePrivacyApprovalReport(value: unknown): PrivacyApprovalReport | null {
  if (!isRecord(value) || value.status !== "approved") return null;
  if (
    typeof value.dataset_id !== "string" ||
    typeof value.approved_at !== "string" ||
    typeof value.approver_user_id !== "string" ||
    typeof value.dataset_hash !== "string" ||
    typeof value.mapping_hash !== "string" ||
    typeof value.redaction_version !== "string"
  ) {
    return null;
  }
  return value as unknown as PrivacyApprovalReport;
}

function parseDatasetDeletionReport(value: unknown): DatasetDeletionReport | null {
  if (!isRecord(value) || value.status !== "deleted") return null;
  if (
    typeof value.dataset_id !== "string" ||
    typeof value.completed_at !== "string" ||
    typeof value.raw_object_deleted !== "boolean" ||
    value.primary_storage !== "deleted" ||
    typeof value.backup_erasure !== "string"
  ) {
    return null;
  }
  return value as unknown as DatasetDeletionReport;
}

function parseCategoryAnalysisReport(value: unknown): CategoryAnalysisReport | null {
  if (!isRecord(value) || value.status !== "completed") return null;
  if (
    typeof value.analysis_id !== "string" ||
    typeof value.dataset_id !== "string" ||
    typeof value.split_seed !== "number" ||
    !isRecord(value.split) ||
    typeof value.split.train !== "number" ||
    typeof value.split.validation !== "number" ||
    typeof value.split.test !== "number" ||
    typeof value.embedding_version !== "string" ||
    typeof value.naming_version !== "string" ||
    typeof value.stability_score !== "number" ||
    typeof value.methodology_note !== "string" ||
    !Array.isArray(value.categories) ||
    !value.categories.every(isDiscoveredCategory)
  ) {
    return null;
  }
  return value as unknown as CategoryAnalysisReport;
}

function parseOpportunityScoringReport(value: unknown): OpportunityScoringReport | null {
  if (
    !isRecord(value) ||
    value.status !== "completed" ||
    typeof value.scoring_id !== "string" ||
    typeof value.analysis_id !== "string" ||
    typeof value.dataset_id !== "string" ||
    typeof value.scoring_version !== "string" ||
    typeof value.methodology_note !== "string" ||
    !Array.isArray(value.opportunities) ||
    !value.opportunities.every(isOpportunityScore)
  ) {
    return null;
  }
  return value as unknown as OpportunityScoringReport;
}

function isOpportunityScore(value: unknown): boolean {
  return (
    isRecord(value) &&
    typeof value.category_id === "string" &&
    typeof value.rank === "number" &&
    typeof value.score === "number" &&
    typeof value.mandatory_review === "boolean" &&
    Array.isArray(value.risk_flags) &&
    value.risk_flags.every((flag) => typeof flag === "string") &&
    typeof value.explanation === "string" &&
    Array.isArray(value.components) &&
    value.components.every(
      (component) =>
        isRecord(component) &&
        typeof component.key === "string" &&
        typeof component.label === "string" &&
        typeof component.score === "number" &&
        typeof component.weight === "number" &&
        ["heuristic", "directional", "unavailable"].includes(String(component.status)) &&
        typeof component.formula === "string" &&
        typeof component.sample_size === "number",
    )
  );
}

function parseWorkflowCandidateGenerationReport(
  value: unknown,
): WorkflowCandidateGenerationReport | null {
  if (
    !isRecord(value) ||
    typeof value.generation_id !== "string" ||
    typeof value.dataset_id !== "string" ||
    typeof value.scoring_id !== "string" ||
    typeof value.generator_version !== "string" ||
    typeof value.methodology_note !== "string" ||
    !Array.isArray(value.candidates) ||
    !value.candidates.every(isWorkflowCandidate)
  ) {
    return null;
  }
  return value as unknown as WorkflowCandidateGenerationReport;
}

function isWorkflowCandidate(value: unknown): boolean {
  return (
    isRecord(value) &&
    typeof value.workflow_candidate_id === "string" &&
    typeof value.category_id === "string" &&
    typeof value.treatment === "string" &&
    typeof value.summary === "string" &&
    Array.isArray(value.reasons_for_automation) &&
    value.reasons_for_automation.every((reason) => typeof reason === "string") &&
    Array.isArray(value.reasons_against_automation) &&
    value.reasons_against_automation.every((reason) => typeof reason === "string") &&
    Array.isArray(value.risk_flags) &&
    value.risk_flags.every((flag) => typeof flag === "string") &&
    isRecord(value.thresholds) &&
    typeof value.thresholds.minimum_evidence_coverage === "number" &&
    typeof value.thresholds.minimum_confidence_score === "number" &&
    Array.isArray(value.steps) &&
    value.steps.every(isWorkflowStep)
  );
}

function isWorkflowStep(value: unknown): boolean {
  return (
    isRecord(value) &&
    typeof value.step_id === "string" &&
    typeof value.activity_name === "string" &&
    isStringArray(value.input_fields) &&
    isStringArray(value.output_fields) &&
    isStringArray(value.required_evidence) &&
    typeof value.timeout_seconds === "number" &&
    typeof value.on_error === "string" &&
    typeof value.requires_human_approval === "boolean"
  );
}

function isDiscoveredCategory(value: unknown): boolean {
  return (
    isRecord(value) &&
    typeof value.category_id === "string" &&
    typeof value.name === "string" &&
    (value.disposition === "stable" || value.disposition === "human_review") &&
    typeof value.ticket_count === "number" &&
    typeof value.train_count === "number" &&
    typeof value.validation_count === "number" &&
    typeof value.test_count === "number" &&
    typeof value.stability_score === "number" &&
    Array.isArray(value.historical_labels) &&
    value.historical_labels.every(
      (item) =>
        isRecord(item) && typeof item.label === "string" && typeof item.train_count === "number",
    ) &&
    Array.isArray(value.representative_evidence) &&
    value.representative_evidence.every(
      (item) =>
        isRecord(item) &&
        typeof item.ticket_id === "string" &&
        typeof item.redacted_text === "string",
    )
  );
}

function isValidationIssue(value: unknown): value is ValidationIssue {
  return (
    isRecord(value) &&
    typeof value.code === "string" &&
    (value.severity === "error" || value.severity === "warning") &&
    typeof value.message === "string" &&
    typeof value.affected_rows === "number"
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isStringRecord(value: unknown): value is Record<string, string> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "string");
}

function isNumberRecord(value: unknown): value is Record<string, number> {
  return isRecord(value) && Object.values(value).every((item) => typeof item === "number");
}

function isStringArray(value: unknown): value is string[] {
  return Array.isArray(value) && value.every((item) => typeof item === "string");
}
