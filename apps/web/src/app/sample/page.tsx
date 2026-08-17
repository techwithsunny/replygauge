import type { Metadata } from "next";
import Link from "next/link";

import { ArrowIcon } from "../../components/arrow-icon";

export const metadata: Metadata = {
  description: "Run the built-in ResolveLab synthetic support-ticket evaluation.",
  title: "Sample evaluation",
};

const stages = [
  ["Dataset selected", "240 synthetic support tickets", "complete"],
  [
    "Evaluation preview ready",
    "Deterministic analysis will begin when the local runner is connected",
    "active",
  ],
  ["Report", "Results will appear here when the runner is connected", "pending"],
] as const;

export default function SamplePage() {
  return (
    <main id="main-content" className="sample-page shell" tabIndex={-1}>
      <div className="sample-heading">
        <div>
          <h1>Your sample workspace is ready.</h1>
          <p>
            The sample workspace is set up with a synthetic dataset. Deterministic analysis will
            begin here when the local evaluation runner is connected.
          </p>
        </div>
        <span className="data-label">Synthetic data</span>
      </div>

      <section className="run-status" aria-labelledby="run-status-title">
        <div className="run-status-heading">
          <div>
            <h2 id="run-status-title">Sample evaluation requested</h2>
          </div>
          <span className="status-indicator" role="status">
            Onboarding ready
          </span>
        </div>
        <ol className="stage-list">
          {stages.map(([title, detail, status], index) => (
            <li className={`stage stage-${status}`} key={title}>
              <span className="stage-marker" aria-hidden="true">
                {index + 1}
              </span>
              <div>
                <strong>{title}</strong>
                <span>{detail}</span>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <aside className="sample-disclosure" aria-labelledby="sample-disclosure-title">
        <h2 id="sample-disclosure-title">What this sample will—and will not—show</h2>
        <div>
          <p>
            <strong>It will show:</strong> category patterns, one guarded automation candidate,
            held-out scoring, projected operational metrics, and an activity trace.
          </p>
          <p>
            <strong>It will not use:</strong> real tickets, uploads, customer data, provider calls,
            authentication, or paid infrastructure.
          </p>
        </div>
      </aside>

      <Link className="text-link back-link" href="/">
        <ArrowIcon direction="left" /> Back to overview
      </Link>
    </main>
  );
}
