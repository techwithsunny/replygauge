/** Infrastructure-level contracts available during WP-0.1. */

export const healthStates = ["ok", "degraded"] as const;
export type HealthState = (typeof healthStates)[number];

export const dependencyStates = ["available", "unavailable"] as const;
export type DependencyState = (typeof dependencyStates)[number];

export interface DependencyHealth {
  readonly name: string;
  readonly status: DependencyState;
}

export interface HealthResponse {
  readonly dependencies: readonly DependencyHealth[];
  readonly service: "api" | "web" | "worker";
  readonly status: HealthState;
  readonly version: string;
}

export function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;
  const dependencies = candidate.dependencies;

  return (
    hasOnlyKeys(candidate, ["dependencies", "service", "status", "version"]) &&
    typeof candidate.service === "string" &&
    ["api", "web", "worker"].includes(candidate.service) &&
    typeof candidate.status === "string" &&
    healthStates.includes(candidate.status as HealthState) &&
    typeof candidate.version === "string" &&
    Array.isArray(dependencies) &&
    dependencies.every(isDependencyHealth)
  );
}

function isDependencyHealth(value: unknown): value is DependencyHealth {
  if (typeof value !== "object" || value === null) {
    return false;
  }

  const candidate = value as Record<string, unknown>;

  return (
    hasOnlyKeys(candidate, ["name", "status"]) &&
    typeof candidate.name === "string" &&
    typeof candidate.status === "string" &&
    dependencyStates.includes(candidate.status as DependencyState)
  );
}

function hasOnlyKeys(candidate: Record<string, unknown>, expected: readonly string[]): boolean {
  const actual = Object.keys(candidate).sort();
  return actual.length === expected.length && actual.every((key, index) => key === expected[index]);
}
