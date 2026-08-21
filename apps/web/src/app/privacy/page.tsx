import type { Metadata } from "next";

import { DocumentTable, PublicDocument } from "../../components/public-document";

export const metadata: Metadata = {
  description:
    "ResolveLab privacy policy, data handling, retention, deletion, backup, and provider boundaries.",
  title: "Privacy",
};

const retentionRows = [
  [
    "Raw CSV and temporary privacy-worker copy",
    "Deleted immediately after successful redaction; every other path has a hard 24-hour deadline.",
  ],
  [
    "Redacted ticket rows, redacted artifacts, and detailed trace projections",
    "Seven days, or earlier when the user deletes the dataset.",
  ],
  ["Generated private exports", "Seven days or deletion of the parent run, whichever comes first."],
  [
    "Aggregate reports, run configuration, and aggregate metrics",
    "30 days, or earlier when the user deletes the associated data.",
  ],
  [
    "Synthetic fixture and shared sample report",
    "May be retained indefinitely because it is non-user-specific; anonymous per-run state expires within 24 hours.",
  ],
  [
    "Content-free deletion and security evidence",
    "365 days. It contains opaque or hashed identifiers, event type, deadline, status, and timestamps only.",
  ],
  [
    "Account and workspace metadata",
    "While the account exists; deletion revokes access immediately and completes primary deletion within 24 hours.",
  ],
] as const;

export default function PrivacyPage() {
  return (
    <PublicDocument
      description="This policy explains the data ResolveLab needs, the data it refuses, and the deadlines that continue to apply when processing fails. The current repository remains synthetic-only and is not a deployed public service."
      sections={[
        {
          id: "scope",
          title: "Scope and current status",
          content: (
            <>
              <p>
                This document is the operating policy for the planned ResolveLab public beta. It
                covers the public synthetic sample, account and workspace records, uploaded CSVs,
                evaluation results, exports, operational security records, and service telemetry.
              </p>
              <p className="document-callout">
                Real customer tickets remain prohibited in the current build. A public deployment
                cannot open until the production privacy, security, deletion, and operations gates
                are verified.
              </p>
            </>
          ),
        },
        {
          id: "data",
          title: "Data ResolveLab handles",
          content: (
            <>
              <h3>Public sample</h3>
              <p>
                The sample uses a versioned set of invented support tickets. It requires no account
                and no external model provider. ResolveLab may retain the shared aggregate report,
                but does not need a visitor profile or raw ticket content for this path.
              </p>
              <h3>Private workspace</h3>
              <p>
                A workspace needs an email address, an opaque user identifier, authentication and
                session records, workspace ownership, and bounded request-security records. Uploads
                require a verified email. Rate controls use one-way salted identifiers; raw client
                addresses are not application records.
              </p>
              <h3>Uploaded evaluation data</h3>
              <p>
                ResolveLab accepts only a bounded UTF-8 CSV that the user is authorised to evaluate
                and has already minimised. Raw bytes stay in private object storage and the privacy
                worker. PostgreSQL receives redacted canonical rows, hashes, configuration,
                aggregate metrics, and content-free lifecycle evidence.
              </p>
              <h3>Telemetry</h3>
              <p>
                Traces, metrics, and logs are allowlisted. They may contain service names, safe
                states, timing, counts, cost, and one-way workspace correlation. They must not
                contain ticket text, prompts, provider responses, filenames, email addresses,
                secrets, raw errors, or raw workspace identifiers.
              </p>
              <p>
                Launch analytics are aggregate counters for sample, upload, evaluation, export,
                deletion, and usefulness events. They contain no user, account, workspace, dataset,
                run, filename, or session identifier. The usefulness question accepts only Yes,
                Partly, or Not yet; there is no free-text analytics field.
              </p>
            </>
          ),
        },
        {
          id: "retention",
          title: "Retention schedule",
          content: (
            <>
              <p>
                These are defaults and maximums for the first public beta. A user-selected earlier
                deletion wins. Application deletion is the primary control; database jobs and
                object-storage lifecycle rules are independent safety nets.
              </p>
              <DocumentTable
                columns={["Data class", "Default and maximum behavior"]}
                rows={retentionRows}
              />
            </>
          ),
        },
        {
          id: "deletion",
          title: "Deletion and backups",
          content: (
            <>
              <p>
                Successful redaction deletes the raw object before privacy approval can be recorded.
                Failed, abandoned, or interrupted processing keeps a durable deletion deadline, and
                a separate worker retries without loading ticket text. Dataset deletion removes
                primary rows and objects and returns content-free evidence of the result.
              </p>
              <p>
                Production point-in-time restore history and service backups are limited to a
                rolling seven-day window. Primary deletion happens within the stated deadline;
                encrypted backup copies may remain inaccessible until that restore window expires.
                After a restore, deletion tombstones and deadlines must be replayed before normal
                service resumes. Object versioning stays disabled unless every version can be
                deleted under the same policy.
              </p>
              <p className="document-callout">
                ResolveLab does not claim instant erasure from backups. The seven-day restore window
                is the disclosed outer bound for inaccessible backup copies.
              </p>
            </>
          ),
        },
        {
          id: "providers",
          title: "Processors, providers, and location",
          content: (
            <>
              <p>
                The intended production architecture confines private data to the approved EU
                deployment boundary: a managed PostgreSQL database, private S3-compatible object
                storage, the API and worker runtime, durable workflow state containing identifiers
                only, and privacy-safe observability.
              </p>
              <p>
                No production model provider is enabled. A future provider cannot receive uploaded
                text until its model, region, terms, retention posture, purpose, and cost are
                approved. Provider-hosted files, conversations, vector stores, and remote tools are
                outside the first release. A run must disclose the provider, model configuration,
                prompt and judge versions, usage, cost, and latency when external calls exist.
              </p>
              <p>
                A complete production subprocessor list and privacy contact must be published with
                deployment. The absence of those two items is a release blocker, not permission to
                process private data silently.
              </p>
            </>
          ),
        },
        {
          id: "choices",
          title: "User choices and requests",
          content: (
            <>
              <ul>
                <li>Use the anonymous synthetic sample without creating an account.</li>
                <li>Review redacted examples and residual risk before approving analysis.</li>
                <li>Delete a dataset before its automatic expiry.</li>
                <li>Decline model-backed processing and keep work in human review.</li>
                <li>Request account access or deletion through the deployment privacy contact.</li>
              </ul>
              <p>
                Do not place ticket content, credentials, personal data, or verification links in a
                public issue. The deployed service must publish a private privacy-request channel
                before accepting users.
              </p>
            </>
          ),
        },
      ]}
      title="Privacy, with deadlines instead of vague promises."
    />
  );
}
