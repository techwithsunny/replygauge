import type { Metadata } from "next";

import { PublicDocument } from "../../components/public-document";
import { publicPageMetadata } from "../../lib/seo";

export const metadata: Metadata = publicPageMetadata({
  description:
    "ReplyGauge security overview covering identity, isolation, uploads, model boundaries, workflows, and known gaps.",
  path: "/security",
  title: "Security",
});

export default function SecurityPage() {
  return (
    <PublicDocument
      description="ReplyGauge layers identity, workspace isolation, privacy processing, cost admission, and evidence gates. This overview states what the repository implements and what still blocks production release."
      sections={[
        {
          id: "principles",
          title: "Security principles",
          content: (
            <ul>
              <li>Treat every upload as hostile and sensitive, even when labelled anonymised.</li>
              <li>Keep raw bytes on the shortest path and delete them before analysis approval.</li>
              <li>Resolve identity and workspace ownership before looking up private resources.</li>
              <li>Send only typed, redacted, bounded operations through the model gateway.</li>
              <li>Prefer safe abstention and human review to an unsupported answer.</li>
              <li>Keep telemetry and audit evidence content-free by construction.</li>
              <li>
                Make budgets, timeouts, retries, cancellation, and deletion independently
                enforceable.
              </li>
            </ul>
          ),
        },
        {
          id: "identity",
          title: "Identity and workspace isolation",
          content: (
            <>
              <p>
                The public synthetic sample is anonymous. Private uploads use self-hosted
                authentication, host-only secure cookies in production, exact-origin mutation
                checks, short-lived audience-bound JWTs, verified email, and API-side signature,
                issuer, audience, expiry, subject, and claim validation.
              </p>
              <p>
                FastAPI loads workspace ownership rather than trusting a role in the token. Private
                queries use explicit workspace predicates and PostgreSQL row-level security. A
                cross-workspace identifier returns the same result as an identifier that does not
                exist. Request limits apply independently to one-way client and workspace hashes.
              </p>
            </>
          ),
        },
        {
          id: "uploads",
          title: "Upload and deletion boundary",
          content: (
            <>
              <p>
                The browser uploads one plain UTF-8 CSV directly to a private S3-compatible bucket
                through a five-minute presigned PUT bound to one opaque object key. The web
                application never proxies the file body. Stored content type and size are checked
                before reading; mismatches, archives, compressed payloads, oversized objects, cells,
                rows, and columns are rejected under explicit limits.
              </p>
              <p>
                Presidio plus custom recognisers scans every cell before redacted rows enter the
                database. Users review aggregate findings and bounded redacted examples, acknowledge
                residual risk, and approve the exact mapping and content hash. The raw object is
                deleted before that approval can unlock analysis; durable deadlines and a separate
                worker cover failure paths.
              </p>
            </>
          ),
        },
        {
          id: "models",
          title: "Model and automation boundary",
          content: (
            <>
              <p>
                The provider-neutral gateway accepts closed typed operations, not arbitrary public
                prompts. It applies size bounds, an explicit untrusted-data envelope, a final
                privacy scan, immutable prompt versions, schema validation, idempotency, deadlines,
                and atomic cost reservation before a provider dispatch can count as valid.
              </p>
              <p>
                The gateway also checks, right before every external call, that the dataset&apos;s
                owner has agreed to send its redacted text to Anthropic. Without that, or after a
                withdrawal, the call isn&apos;t made. The check runs on the server, so skipping the
                tick box in the browser changes nothing.
              </p>
              <p>
                Evidence retrieval is train-only. Unsupported citations, low evidence, low rubric
                scores, and mandatory-risk categories abstain or route to a person. n8n exports are
                disabled, manual-only, credential-free, endpoint-free, and import-tested in a
                network-isolated pinned container.
              </p>
            </>
          ),
        },
        {
          id: "operations",
          title: "Workflow, cost, and supply-chain controls",
          content: (
            <>
              <ul>
                <li>
                  Temporal history contains identifiers and lifecycle state, not ticket bodies.
                </li>
                <li>
                  Activities have versioned idempotency keys, timeouts, heartbeats, bounded retries,
                  and cancellation.
                </li>
                <li>
                  Provider calls reserve run, workspace, and site-wide daily budget before dispatch
                  and replace that estimate with the actual cost once. A call that times out counts
                  at its highest possible cost. A call that would pass any of those limits is
                  refused.
                </li>
                <li>
                  Public sample work is deterministic, cached, rate-limited, budgeted, and
                  independently pausable.
                </li>
                <li>Queued and running evaluations are capped atomically per workspace.</li>
                <li>
                  CI pins actions, dependencies, runtimes, and container images and blocks high or
                  critical scan findings.
                </li>
              </ul>
              <p>
                OpenTelemetry applications emit only allowlisted attributes; the Collector performs
                a second deletion pass for common credential, URL, connection, and raw-error fields.
              </p>
            </>
          ),
        },
        {
          id: "assurance",
          title: "Assurance and current limitations",
          content: (
            <>
              <p className="document-callout">
                ReplyGauge is not claiming SOC 2, ISO 27001, HIPAA, PCI DSS, penetration-test, or
                regulatory certification. Passing repository tests is evidence about the tested
                build, not proof that a future deployment is secure.
              </p>
              <ul>
                <li>
                  Production IAM, network policy, secrets, and database roles are not yet verified.
                </li>
                <li>
                  Managed backup restoration and deletion-tombstone replay still require a
                  production drill.
                </li>
                <li>
                  Automated PII detection and prompt-injection controls reduce risk but cannot
                  eliminate it.
                </li>
                <li>
                  The current CSP still permits framework-required inline script and style behavior.
                </li>
                <li>
                  A deployed penetration test and private vulnerability-reporting channel remain
                  release gates.
                </li>
              </ul>
            </>
          ),
        },
        {
          id: "reporting",
          title: "Reporting a security concern",
          content: (
            <>
              <p>
                Do not include ticket content, personal data, credentials, verification codes, or
                exploit payloads in a public issue. A dedicated private reporting address, response
                targets, safe-harbour statement, and incident escalation path must be published
                before the service accepts public users.
              </p>
              <p>
                Until that channel exists, do not test the undeployed service against real data or
                represent the repository as a live vulnerability-disclosure programme.
              </p>
            </>
          ),
        },
      ]}
      title="Security is a chain of boundaries, not a badge."
    />
  );
}
