import type { Metadata } from "next";
import Link from "next/link";

import { ArrowIcon } from "../../components/arrow-icon";
import { DocumentTable, PublicDocument } from "../../components/public-document";
import { publicPageMetadata } from "../../lib/seo";

export const metadata: Metadata = publicPageMetadata({
  description:
    "ReplyGauge evaluation methodology, metric definitions, model disclosure, reproducibility, and known limitations.",
  path: "/methodology",
  title: "Methodology",
});

const statusRows = [
  ["Measured", "Calculated directly from the evaluated dataset and stated split."],
  ["Estimated", "Derived from recorded evaluation values and an explicit operating assumption."],
  ["Heuristic", "A directional value from a documented baseline rule that is not calibrated."],
  [
    "Unavailable",
    "Evidence or a valid denominator is missing; ReplyGauge returns no numeric stand-in.",
  ],
] as const;

const metricRows = [
  ["Routing accuracy", "Correct historical-category routes ÷ labelled held-out tickets."],
  ["Routing macro F1", "Unweighted mean of per-class F1 across the complete confusion grid."],
  ["Evidence coverage", "Supported factual claims ÷ all factual claims in referenced drafts."],
  ["Unsupported-claim rate", "Unsupported judged claims ÷ all judged claims."],
  ["Task-completion score", "Mean score from the versioned, separately configured reply judge."],
  ["Abstention rate", "Insufficient-evidence outcomes ÷ evaluated tickets."],
  ["Human-review rate", "Human-review plus insufficient-evidence outcomes ÷ evaluated tickets."],
  ["Automation coverage", "Tickets selected above the configured gates ÷ evaluated tickets."],
  ["Quality among selected", "Selected tickets passing reply rules ÷ selected tickets."],
  ["Projected deflection", "Eligible correct-enough held-out tickets ÷ all held-out tickets."],
  ["Cost per evaluated ticket", "Recorded model and judge cost ÷ evaluated tickets."],
  ["Cost per projected resolution", "Recorded model and judge cost ÷ projected resolved tickets."],
  ["Per-ticket p50 latency", "Median recorded model and judge latency per evaluated ticket."],
  ["Per-ticket p95 latency", "Nearest-rank 95th percentile of recorded per-ticket latency."],
] as const;

export default function MethodologyPage() {
  return (
    <PublicDocument
      description="ReplyGauge fixes the taxonomy and workflow before looking at the test split, keeps evidence provenance visible, and labels every result according to what the evaluation can actually support."
      sections={[
        {
          id: "claims",
          title: "Result labels",
          content: (
            <>
              <p>
                A number is not useful without its claim type, sample size, formula, and definition
                version. ReplyGauge does not replace missing evidence with zero and does not call a
                projection an observed production outcome.
              </p>
              <DocumentTable columns={["Status", "Meaning"]} rows={statusRows} />
            </>
          ),
        },
        {
          id: "data-split",
          title: "Dataset and split discipline",
          content: (
            <>
              <p>
                The built-in fixture contains 300 invented, resolved support tickets with a
                versioned manifest and canaries. Uploaded evaluation is bounded to 100–5,000 rows. A
                recorded seed assigns a stratified 70/15/15 train, validation, and test split when
                historical categories are available.
              </p>
              <ul>
                <li>Train data may shape categories, names, evidence, and workflow proposals.</li>
                <li>Validation data may support threshold and configuration selection.</li>
                <li>Test data is reserved for the final held-out evaluation.</li>
                <li>
                  Evidence cited for a held-out ticket must resolve to an active train-only source.
                </li>
              </ul>
              <p>
                The evaluation identity binds the dataset hash, split seed, taxonomy pipeline,
                workflow generator, decision policy, judge, thresholds, and evaluated ticket and
                decision identifiers. Changing one creates a different evaluation rather than
                rewriting an old result.
              </p>
            </>
          ),
        },
        {
          id: "discovery",
          title: "Category discovery and opportunity scoring",
          content: (
            <>
              <p>
                Category discovery uses train tickets only. The local baseline derives versioned
                feature vectors from redacted text, groups tickets, tests stability, and names the
                fixed taxonomy. Validation and test assignments are attached only after the taxonomy
                is fixed; representative examples remain train-only and redacted.
              </p>
              <p>
                Opportunity score version <code>opportunity-scoring-v1</code> combines volume (18%),
                repeatability (17%), resolution consistency (18%), evidence coverage (18%),
                estimated effort (12%), and value (17%). A separate risk penalty has weight 35%.
                Missing components contribute a conservative zero rather than a fabricated measured
                value.
              </p>
              <p>
                Security, privacy, billing disputes, refunds, legal threats, safety, account
                ownership, identity, and sensitive-data categories require human review and cap the
                opportunity score at 0.19. Volume and business value cannot buy their way around
                that policy.
              </p>
            </>
          ),
        },
        {
          id: "drafts",
          title: "Evidence-backed drafts and abstention",
          content: (
            <>
              <p>
                A held-out ticket retrieves evidence from the fixed train scope. The generator must
                return a typed decision, citations, risk flags, missing information, and a bounded
                draft when appropriate. Every citation is reconstructed from the active evidence
                set; unsupported evidence identifiers and claims fail validation.
              </p>
              <p>
                Confidence is a deterministic rubric over retrieval coverage, answer consistency,
                schema validation, and policy risk. It is not model self-confidence or a calibrated
                probability. Low evidence, low rubric score, unsupported claims, or mandatory risk
                produces <em>insufficient evidence</em> or <em>needs human review</em>, not a
                polished guess.
              </p>
            </>
          ),
        },
        {
          id: "metrics",
          title: "Metric definitions",
          content: (
            <>
              <p>
                Routing metrics require historical labels. Reply metrics require a reference
                resolution and a versioned judge result. Samples below 30 are directional. A metric
                is unavailable when its evidence or denominator does not exist.
              </p>
              <DocumentTable columns={["Metric", "Version 1.0 definition"]} rows={metricRows} />
              <p className="document-callout">
                Projected deflection is not actual deflection. It is the held-out share that passes
                evidence, risk, threshold, and reply-quality gates under one recorded configuration.
              </p>
            </>
          ),
        },
        {
          id: "models",
          title: "Model and provider disclosure",
          content: (
            <>
              <p>
                The public sample uses <code>deterministic-no-model</code>, makes zero external
                model calls, and reports model cost as measured zero. Private evaluation uses
                deterministic, network-free adapters behind a provider-neutral gateway unless the
                dataset&apos;s owner agrees to Claude drafting. Those adapters prove contracts and
                failure behavior; they do not prove production model quality.
              </p>
              <p>
                The only external model ReplyGauge can use is Anthropic&apos;s Claude Opus 5.6,
                called through LangChain inside a LangGraph workflow. It can be switched off for the
                whole site. When it is on, it runs only for a dataset whose owner ticked the box
                that says what is sent to Anthropic. The{" "}
                <a href="/privacy#providers">privacy policy</a> has the details. Every other dataset
                gets the deterministic adapter, which never writes a draft.
              </p>
              <p>
                Each decision names its model configuration and prompt version, so you can tell
                which one produced it. The cost of a ticket includes attempts that failed.
                Claude&apos;s draft quality on this task has not been measured yet, and none of the
                public sample results come from it.
              </p>
              <p>
                A generation model cannot be the only judge of its own result. When the configured
                judge matches the generator, the report must warn the user; deterministic evidence
                and policy checks remain independent in every case.
              </p>
            </>
          ),
        },
        {
          id: "limitations",
          title: "Known limitations",
          content: (
            <>
              <ul>
                <li>The synthetic fixture is a product demonstration, not a customer benchmark.</li>
                <li>Projected metrics are not causal estimates of production impact.</li>
                <li>
                  Small or imbalanced samples can make category and threshold results unstable.
                </li>
                <li>
                  Historical categories and resolutions may encode inconsistent human practice.
                </li>
                <li>
                  Local feature vectors and token-overlap judging are transparent baselines, not
                  semantic proof.
                </li>
                <li>Automated redaction can miss sensitive data; user review remains required.</li>
                <li>
                  The current fixture and recogniser evaluation are English-first; multilingual
                  quality is unproven.
                </li>
                <li>
                  No live support-system connector, outbound action, or actual-deflection
                  measurement exists.
                </li>
                <li>
                  No external production model has passed the repository&apos;s regression and
                  retention gates.
                </li>
              </ul>
              <p>
                Threshold sweeps reuse persisted held-out decisions and do not dispatch new model
                calls. They show the quality-versus-coverage trade-off for the recorded evidence,
                model, and policy versions; they do not discover a universally optimal threshold.
              </p>
            </>
          ),
        },
        {
          id: "reproduce",
          title: "Reproduce the sample",
          content: (
            <>
              <p>
                The fixture, manifest, taxonomy, prompt assets, scoring weights, schema versions,
                evaluation configuration, and deterministic adapters are pinned in the repository.
                The report exposes the fixture version, split seed, code revision when available,
                configuration identifiers, definition version, and sample size needed to explain a
                result.
              </p>
              <div className="page-action">
                <Link className="button button-primary" href="/sample?autostart=1">
                  Run the synthetic evaluation <ArrowIcon />
                </Link>
              </div>
            </>
          ),
        },
      ]}
      title="Evidence should remain legible after the score appears."
    />
  );
}
