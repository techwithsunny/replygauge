import type { Metadata } from "next";

import { PublicDocument } from "../../components/public-document";
import { publicPageMetadata } from "../../lib/seo";

export const metadata: Metadata = publicPageMetadata({
  description: "ReplyGauge acceptable-use rules and prohibited data for support-ticket evaluation.",
  path: "/acceptable-use",
  title: "Acceptable use",
});

export default function AcceptableUsePage() {
  return (
    <PublicDocument
      description="ReplyGauge is a bounded evaluator, not a live support agent or a place to store unrestricted customer data. These rules protect ticket subjects, workspace owners, providers, and the public demo."
      sections={[
        {
          id: "intended-use",
          title: "Intended use",
          content: (
            <>
              <p>
                The public sample is open to inspection and uses invented tickets only. The planned
                private beta is for authorised support teams evaluating a minimised, anonymised
                export of resolved tickets before any automation reaches a live system.
              </p>
              <ul>
                <li>Explore repetitive support categories and documented workflow candidates.</li>
                <li>Evaluate evidence-backed drafts on a held-out split.</li>
                <li>
                  Inspect projected quality, coverage, cost, latency, and human-review trade-offs.
                </li>
                <li>
                  Download disabled, credential-free implementation artifacts for human review.
                </li>
              </ul>
              <p className="document-callout">
                The current repository accepts synthetic data only. Do not upload real customer or
                employee records until every public-beta release gate is complete.
              </p>
            </>
          ),
        },
        {
          id: "prohibited-data",
          title: "Prohibited data",
          content: (
            <>
              <p>Do not submit or intentionally include:</p>
              <ul>
                <li>Passwords, API keys, session tokens, private keys, or other credentials.</li>
                <li>
                  Payment-card data, bank details, tax identifiers, or government identifiers.
                </li>
                <li>
                  Health, biometric, genetic, precise-location, or other special-category data.
                </li>
                <li>
                  Data about children or people who cannot lawfully consent to the processing.
                </li>
                <li>
                  Attorney-client, law-enforcement, defence, classified, or export-controlled
                  material.
                </li>
                <li>
                  Raw identity documents, authentication factors, or account-recovery answers.
                </li>
                <li>
                  Malware, exploit payloads, or links intended to compromise a person or service.
                </li>
                <li>Any ticket data you do not have authority and a lawful basis to evaluate.</li>
              </ul>
              <p>
                Automated redaction reduces risk but is not a guarantee. A user remains responsible
                for minimising the source export and reviewing the redacted preview before analysis.
              </p>
            </>
          ),
        },
        {
          id: "prohibited-behavior",
          title: "Prohibited behavior",
          content: (
            <ul>
              <li>Attempting to access, enumerate, or interfere with another workspace.</li>
              <li>
                Bypassing rate limits, budgets, review gates, deletion controls, or authentication.
              </li>
              <li>Using generated text as an unreviewed answer in a live support channel.</li>
              <li>
                Connecting exports to credentials, schedules, or production actions without testing.
              </li>
              <li>Representing projected deflection as actual operational performance.</li>
              <li>
                Using the service for surveillance, discrimination, fraud, harassment, or unlawful
                decisions.
              </li>
              <li>
                Probing for vulnerabilities in a way that risks private data or service
                availability.
              </li>
              <li>
                Reselling access, automating account creation, scraping the service, or coordinating
                abuse.
              </li>
            </ul>
          ),
        },
        {
          id: "human-control",
          title: "Human control is mandatory",
          content: (
            <>
              <p>
                ReplyGauge proposals are evidence for a deployment decision, not permission to
                automate. Security, privacy, billing disputes, refunds, legal threats, safety,
                identity, account ownership, and sensitive-data cases remain mandatory human-review
                paths. Confidence and volume cannot override that policy.
              </p>
              <p>
                An exported workflow is disabled and contains no credentials, endpoints, or active
                schedules. The recipient must review it, configure it in a separate environment,
                exercise failure and rollback paths, and deliberately activate it in their own
                system.
              </p>
            </>
          ),
        },
        {
          id: "enforcement",
          title: "Enforcement and safe reporting",
          content: (
            <>
              <p>
                ReplyGauge may reject an upload, throttle work, force human review, cancel a run,
                disable the public demo, suspend access, or delete prohibited data when needed to
                protect people, the service, or its cost boundary. Content-free security evidence
                may be retained under the published schedule.
              </p>
              <p>
                Do not test suspected vulnerabilities with real tickets or include sensitive data in
                a public report. A private security-reporting channel and response expectations must
                be published before public beta; until then, the repository is not accepting a
                production security-testing programme.
              </p>
            </>
          ),
        },
      ]}
      title="Use ReplyGauge to evaluate, never to act without review."
    />
  );
}
