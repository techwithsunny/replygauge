import type { Metadata } from "next";
import Link from "next/link";

import { ArrowIcon } from "../components/arrow-icon";
import { publicPageMetadata, siteDescription } from "../lib/seo";

export const metadata: Metadata = publicPageMetadata({
  absoluteTitle: true,
  description: siteDescription,
  path: "/",
  title: "ReplyGauge — support automation evaluation",
});

const sampleCategories = [
  { category: "Account access", count: 84, decision: "Evaluate", tone: "candidate" },
  { category: "Refund request", count: 61, decision: "Human review", tone: "review" },
  { category: "Security alert", count: 22, decision: "Human review", tone: "review" },
] as const;

const evaluationSteps = [
  ["01", "Find repetition", "Group recurring support needs without hiding the long tail."],
  ["02", "Propose guardrails", "Define evidence, exclusions, and escalation before scoring."],
  ["03", "Test held-out cases", "Evaluate on tickets the proposal did not use as examples."],
  ["04", "Report the trade-offs", "Show quality, review load, cost, and latency together."],
] as const;

export default function Home() {
  return (
    <main id="main-content" tabIndex={-1}>
      <section className="hero shell" aria-labelledby="page-title">
        <div className="hero-copy">
          <h1 id="page-title">Find the support work AI can handle—and the work it should not.</h1>
          <p className="lede">
            ReplyGauge tests proposed automation against held-out tickets, makes human-review
            boundaries explicit, and reports the operational trade-offs in one evidence trail.
          </p>
          <div className="action-row" aria-label="Get started">
            <Link className="button button-primary" href="/sample?autostart=1" prefetch={false}>
              Run built-in sample <ArrowIcon />
            </Link>
            <Link className="button button-secondary" href="/workspace/new">
              Upload a synthetic CSV
            </Link>
          </div>
          <p className="trust-note">
            The built-in sample loads automatically—no file picker, account, model API key, or paid
            service required. <Link href="/methodology">Read the methodology.</Link>
          </p>
        </div>

        <aside className="evaluation-preview" aria-labelledby="preview-title">
          <div className="preview-heading">
            <div>
              <h2 id="preview-title">Evaluation preview: where should automation stop?</h2>
            </div>
            <span className="data-label">Synthetic</span>
          </div>

          <div className="preview-rule" aria-hidden="true">
            <span />
          </div>

          <div className="preview-list" role="list" aria-label="Illustrative ticket categories">
            {sampleCategories.map(({ category, count, decision, tone }) => (
              <div className="preview-row" role="listitem" key={category}>
                <div>
                  <strong>{category}</strong>
                  <span>{count} sample tickets</span>
                </div>
                <span className={`decision decision-${tone}`}>{decision}</span>
              </div>
            ))}
          </div>

          <div className="preview-outcome">
            <span>Projected deflection</span>
            <strong>Calculated in the sample run</strong>
          </div>
          <p className="preview-caption">
            Illustrative categories—not a benchmark or production recommendation.
          </p>
        </aside>
      </section>

      <section className="principle-strip" aria-label="Evaluation principles">
        <div className="shell principle-strip-inner">
          <p>
            <strong>Held-out evaluation</strong>
            <span>Evidence beyond the proposal examples</span>
          </p>
          <p>
            <strong>Visible abstention</strong>
            <span>Uncertainty routes to people</span>
          </p>
          <p>
            <strong>Operational metrics</strong>
            <span>Quality, cost, latency, and review load</span>
          </p>
        </div>
      </section>

      <section className="process-section shell" aria-labelledby="process-title">
        <div className="section-intro">
          <h2 id="process-title">From ticket patterns to an evidence-backed decision.</h2>
          <p>
            Every output keeps its source, status, and assumptions close. Projections are labelled;
            mandatory review stays visible.
          </p>
        </div>

        <ol className="process-list">
          {evaluationSteps.map(([index, title, description]) => (
            <li key={title}>
              <span className="step-index" aria-hidden="true">
                {index}
              </span>
              <div>
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <section className="sample-invitation shell" aria-labelledby="sample-title">
        <div>
          <h2 id="sample-title">See the evaluation shape before connecting anything.</h2>
        </div>
        <div>
          <p>
            The built-in dataset is deterministic and entirely synthetic, so you can inspect how
            ReplyGauge communicates opportunity, risk, and review requirements.
          </p>
          <Link className="button button-inverse" href="/sample?autostart=1" prefetch={false}>
            Run built-in sample <ArrowIcon />
          </Link>
        </div>
      </section>
    </main>
  );
}
