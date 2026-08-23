import { isHealthResponse, type DependencyHealth } from "@resolvelab/contracts";
import type { Metadata } from "next";

import { apiBaseUrl } from "../../lib/service-endpoints";
import { publicPageMetadata } from "../../lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = publicPageMetadata({
  description: "Current availability of the ReplyGauge application and evaluation services.",
  path: "/status",
  title: "Service status",
});

interface ServiceStatus {
  readonly dependencies: readonly DependencyHealth[];
  readonly operational: boolean;
}

async function loadApiStatus(): Promise<ServiceStatus> {
  try {
    const response = await fetch(`${apiBaseUrl()}/health/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(5_000),
    });
    const payload: unknown = await response.json();
    if (!response.ok || !isHealthResponse(payload) || payload.service !== "api") {
      return { dependencies: [], operational: false };
    }
    return {
      dependencies: payload.dependencies,
      operational: payload.status === "ok",
    };
  } catch {
    return { dependencies: [], operational: false };
  }
}

export default async function StatusPage() {
  const api = await loadApiStatus();
  const overallOperational = api.operational;

  return (
    <main id="main-content" className="status-page shell" tabIndex={-1}>
      <header className="status-heading">
        <span className="data-label">Live service status</span>
        <h1>
          {overallOperational ? "All core systems operational." : "Some services are degraded."}
        </h1>
        <p>
          This page checks the live application and its private evaluation service without exposing
          infrastructure details, credentials, ticket content, or account data.
        </p>
      </header>

      <section className="status-ledger" aria-labelledby="status-ledger-title">
        <h2 id="status-ledger-title">Current availability</h2>
        <StatusRow label="Website and sign-in" operational />
        <StatusRow label="Evaluation and workspace API" operational={api.operational} />
        {api.dependencies.map((dependency) => (
          <StatusRow
            key={dependency.name}
            label={dependencyLabel(dependency.name)}
            operational={dependency.status === "available"}
          />
        ))}
      </section>

      <p className="status-note">
        A green status means the service answered its readiness check. It does not replace
        end-to-end product testing or guarantee uninterrupted availability.
      </p>
    </main>
  );
}

function StatusRow({
  label,
  operational,
}: {
  readonly label: string;
  readonly operational: boolean;
}) {
  return (
    <div className="status-row">
      <span>{label}</span>
      <strong className={operational ? "status-operational" : "status-degraded"}>
        <span aria-hidden="true" />
        {operational ? "Operational" : "Degraded"}
      </strong>
    </div>
  );
}

function dependencyLabel(value: string): string {
  const labels: Record<string, string> = {
    object_store: "Private file storage",
    postgres: "Workspace database",
    temporal: "Durable workflow engine",
  };
  return labels[value] ?? "Supporting service";
}
