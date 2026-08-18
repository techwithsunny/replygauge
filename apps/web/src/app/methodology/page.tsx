import type { Metadata } from "next";
import Link from "next/link";

import { ArrowIcon } from "../../components/arrow-icon";

export const metadata: Metadata = {
  description: "How ResolveLab separates evidence, projections, heuristics, and human review.",
  title: "Methodology",
};

const statuses = [
  ["Measured", "Calculated directly from the evaluated sample and its held-out split."],
  ["Projected", "An estimate that applies measured sample performance to an operating scenario."],
  ["Heuristic", "A directional value based on a documented baseline rule or assumption."],
] as const;

export default function MethodologyPage() {
  return (
    <main id="main-content" className="content-page shell" tabIndex={-1}>
      <header className="content-page-header">
        <h1>Evidence should remain legible after the score appears.</h1>
        <p>
          ResolveLab separates what the sample measured from what it projects or estimates. The
          complete methodology will grow alongside the deterministic evaluator; these are the rules
          the interface already commits to.
        </p>
      </header>

      <section className="definition-section" aria-labelledby="status-title">
        <div className="section-intro compact">
          <h2 id="status-title">Three labels, three different claims.</h2>
        </div>
        <dl className="definition-list">
          {statuses.map(([term, definition]) => (
            <div key={term}>
              <dt>{term}</dt>
              <dd>{definition}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="method-note" aria-labelledby="sample-rule-title">
        <h2 id="sample-rule-title">Synthetic in, clearly qualified out.</h2>
        <div className="method-columns">
          <p>
            The public sample contains invented support tickets only. It is a product demonstration,
            not a customer benchmark, and it never requires a paid model provider.
          </p>
          <p>
            Security and refund-related categories remain mandatory human-review paths. A high score
            cannot silently override those policy boundaries.
          </p>
        </div>
      </section>

      <div className="page-action">
        <Link className="button button-primary" href="/sample?autostart=1">
          Try the synthetic sample <ArrowIcon />
        </Link>
      </div>
    </main>
  );
}
