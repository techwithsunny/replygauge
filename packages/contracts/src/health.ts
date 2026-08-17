/** Infrastructure health contracts. */

import { hasExactKeys, isRecord } from "./validation";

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
  if (!isRecord(value)) {
    return false;
  }

  const dependencies = value.dependencies;

  return (
    hasExactKeys(value, ["dependencies", "service", "status", "version"]) &&
    typeof value.service === "string" &&
    ["api", "web", "worker"].includes(value.service) &&
    typeof value.status === "string" &&
    healthStates.includes(value.status as HealthState) &&
    typeof value.version === "string" &&
    Array.isArray(dependencies) &&
    dependencies.every(isDependencyHealth)
  );
}

function isDependencyHealth(value: unknown): value is DependencyHealth {
  if (!isRecord(value)) {
    return false;
  }

  return (
    hasExactKeys(value, ["name", "status"]) &&
    typeof value.name === "string" &&
    typeof value.status === "string" &&
    dependencyStates.includes(value.status as DependencyState)
  );
}
