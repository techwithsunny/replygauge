import type { Metadata } from "next";

import { DocumentTable, PublicDocument } from "../../components/public-document";
import { publicPageMetadata } from "../../lib/seo";

export const metadata: Metadata = publicPageMetadata({
  description:
    "ReplyGauge privacy policy, data handling, retention, deletion, backup, and provider boundaries.",
  path: "/privacy",
  title: "Privacy",
});

const retentionRows = [
  [
    "Raw CSV and temporary privacy-worker copy",
    "Deleted immediately after successful redaction; every other path has a hard 24-hour deadline.",
  ],
  [
    "Redacted ticket rows, redacted artifacts, and detailed trace projections",
    "Seven days, or earlier when the user deletes the dataset.",
  ],
  [
    "Draft replies and other model answers",
    "Kept with the dataset and cleared when it is deleted or expires, after seven days at most.",
  ],
  [
    "Token counts and cost of model calls, without any text",
    "While the workspace exists. A daily spending total for the whole site, with no link to any account, is kept after that.",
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
    "Content-free deletion, consent, and security evidence",
    "365 days. It contains opaque or hashed identifiers, event type, deadline, status, wording version, and timestamps only.",
  ],
  [
    "Account and workspace metadata",
    "While the account exists; deletion revokes access immediately and completes primary deletion within 24 hours.",
  ],
] as const;

export default function PrivacyPage() {
  return (
    <PublicDocument
      description="This policy explains the data ReplyGauge needs, the data it refuses, and the deadlines that continue to apply when processing fails. Public-beta access remains synthetic-only until every production release gate is verified."
      sections={[
        {
          id: "scope",
          title: "Scope and current status",
          content: (
            <>
              <p>
                This document is the operating policy for the planned ReplyGauge public beta. It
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
          title: "Data ReplyGauge handles",
          content: (
            <>
              <h3>Public sample</h3>
              <p>
                The sample uses a versioned set of invented support tickets. It requires no account
                and no external model provider. ReplyGauge may retain the shared aggregate report,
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
                ReplyGauge accepts only a bounded UTF-8 CSV that the user is authorised to evaluate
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
          id: "cookies",
          title: "Cookies and anonymous usage measurement",
          content: (
            <>
              <p>
                Essential first-party cookies keep authentication, CSRF protection, secure sessions,
                rate-control boundaries, and the visitor&apos;s cookie choice working. They are not
                used for advertising and cannot be disabled while using a private workspace. The
                public synthetic sample remains available without an account.
              </p>
              <p>
                Anonymous usage measurement is optional and stays off until the visitor allows it.
                When allowed, ReplyGauge sends only the documented event name and, for the bounded
                usefulness question, one of three fixed answers. It does not send ticket text, file
                names, prompts, replies, evidence, email addresses, account identifiers, or
                workspace identifiers. Choosing Essential only does not reduce product capability.
              </p>
              <p>
                The Cookie settings control in the footer reopens the choice at any time. The
                preference is stored for up to one year in a first-party SameSite=Lax cookie; a new
                choice replaces the old one.
              </p>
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
                primary rows and objects and returns content-free evidence of the result. It also
                clears any draft replies made from that dataset. Costs and token counts stay,
                without text. If you agreed to send text to Anthropic, deleting the dataset here
                can&apos;t delete what Anthropic already received.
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
                ReplyGauge does not claim instant erasure from backups. The seven-day restore window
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
                Ticket and upload content stays in the approved EU application boundary, unless you
                agree to Claude drafting for a dataset as described below. ReplyGauge uses a
                dedicated Hostinger VPS in Paris for the web app, API, workers, PostgreSQL, and
                Temporal, and private Cloudflare R2 buckets with EU jurisdiction for uploaded
                objects and encrypted database backups. Cloudflare also provides authoritative DNS,
                reverse proxying, TLS termination, and request security at the public edge.
              </p>
              <p>
                Grafana Cloud receives only the content-free telemetry allowlist described above.
                The selected Grafana stack and its write-only access policy are in the United
                States; ticket text, uploaded rows, prompts, replies, filenames, email addresses,
                and raw identifiers are prohibited from that stream.
              </p>
              <p>
                Resend sends numeric verification emails from its Ireland dispatch region. It
                receives the recipient address, six-digit one-time code, and transactional delivery
                metadata. Resend documents that account data, metadata, logs, and API records are
                stored in the United States regardless of dispatch region; its data-processing
                agreement includes Standard Contractual Clauses for that transfer. Provider open and
                click tracking is disabled, TLS delivery is enforced, and the sending credential is
                restricted to `auth.replygauge.app`.
              </p>
              <h3>Optional AI drafts by Anthropic&apos;s Claude</h3>
              <p>
                ReplyGauge can ask Claude, an AI model run by Anthropic, to write a draft reply. The
                feature is optional and may be switched off for the whole site. When it is on, your
                workspace shows a tick box for each dataset. It starts empty. Until you tick it and
                save, nothing from that dataset goes to Anthropic, and ReplyGauge uses a built-in
                check that never writes a draft. Approving the redacted preview does not count as
                agreeing to this.
              </p>
              <ul>
                <li>
                  <strong>What is sent:</strong> for each draft, the redacted subject and body of
                  one ticket. With it go up to 20 pieces of evidence from the same dataset: redacted
                  resolutions or agent replies from other tickets, and knowledge references. The
                  ticket and each piece carry an internal ID. We don&apos;t send your file, its
                  name, your email address, or your account ID. Automatic redaction can miss
                  personal details.
                </li>
                <li>
                  <strong>Why:</strong> so Claude can write a draft for you to check.
                </li>
                <li>
                  <strong>How long Anthropic keeps it:</strong> at least 30 days, then it is deleted
                  automatically. Text its systems flag for breaking its usage policy can be kept for
                  up to 2 years, and safety scores for up to 7 years. The law can require longer.
                  See{" "}
                  <a href="https://support.claude.com/en/articles/15425695-covered-models">
                    its rules for this model
                  </a>{" "}
                  and{" "}
                  <a href="https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data">
                    its retention periods
                  </a>
                  .
                </li>
                <li>
                  <strong>Who can read it there:</strong> Anthropic checks it with automated safety
                  systems. It says its staff can&apos;t read it by default, and that a small group
                  of approved reviewers can when something is flagged.
                </li>
                <li>
                  <strong>Training:</strong>{" "}
                  <a href="https://www.anthropic.com/legal/commercial-terms">
                    Anthropic&apos;s commercial terms
                  </a>{" "}
                  say it may not train models on what we send.
                </li>
                <li>
                  <strong>Where it goes:</strong> out of the EU boundary above.{" "}
                  <a href="https://www.anthropic.com/subprocessors">
                    Anthropic&apos;s own suppliers
                  </a>{" "}
                  include cloud hosting worldwide. Its{" "}
                  <a href="https://www.anthropic.com/legal/data-processing-addendum">
                    data processing addendum
                  </a>{" "}
                  uses Standard Contractual Clauses for transfers.
                </li>
              </ul>
              <p>
                You can withdraw at any time on your workspace page. That stops every later request
                for the dataset, including the next one in a draft that is already running. A
                request that has already started may still finish, and text already sent can&apos;t
                be taken back. We record who agreed or withdrew, when, and which wording they saw.
                If the wording changes, or you approve the dataset again, we ask again.
              </p>
              <p>
                Each draft shows its model configuration and prompt version. Provider-hosted files,
                conversations, vector stores, and remote tools are not used.
              </p>
              <p>
                Production subprocessors are Hostinger, Cloudflare, Grafana Labs, and Resend for the
                limited purposes above. Anthropic is one only for datasets whose owner agreed to
                Claude drafting. Material changes to this list require a policy update before the
                new processor receives data. Cloudflare Email Routing provides the private
                privacy-request address published below; its destination is verified and the route
                is active.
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
                <li>
                  Leave the Claude tick box empty, or withdraw later, and keep work in human review.
                </li>
                <li>
                  Request account access or deletion through{" "}
                  <a href="mailto:privacy@replygauge.app">privacy@replygauge.app</a>.
                </li>
              </ul>
              <p>
                Do not place ticket content, credentials, personal data, or verification codes in a
                public issue. Send only the information needed to identify and handle the request to
                the private address above.
              </p>
            </>
          ),
        },
      ]}
      title="Privacy, with deadlines instead of vague promises."
    />
  );
}
