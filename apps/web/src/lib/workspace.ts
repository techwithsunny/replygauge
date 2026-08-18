import { headers } from "next/headers";

import { getAuth } from "./auth-config";

export interface WorkspaceSummary {
  readonly contract_version: "1.0.0";
  readonly workspace_id: string;
  readonly name: string;
  readonly role: "owner";
  readonly dataset_count: number;
  readonly run_count: number;
}

export type WorkspaceView =
  | { readonly status: "authenticated"; readonly workspace: WorkspaceSummary }
  | { readonly status: "failed"; readonly message: string }
  | { readonly status: "unauthenticated" };

export async function getWorkspaceView(): Promise<WorkspaceView> {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) {
    return { status: "unauthenticated" };
  }

  try {
    const access = await auth.api.getToken({ headers: requestHeaders });
    if (!access?.token) {
      return workspaceFailure();
    }

    const apiBaseUrl = process.env.RESOLVELAB_API_BASE_URL ?? "http://127.0.0.1:8000";
    const response = await fetch(`${apiBaseUrl}/api/v1/workspaces/current`, {
      cache: "no-store",
      headers: { Authorization: `Bearer ${access.token}` },
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      return workspaceFailure();
    }

    return { status: "authenticated", workspace: parseWorkspace(await response.json()) };
  } catch {
    return workspaceFailure();
  }
}

function workspaceFailure(): WorkspaceView {
  return {
    status: "failed",
    message: "Your session is active, but the private workspace service is unavailable.",
  };
}

function parseWorkspace(value: unknown): WorkspaceSummary {
  if (!isRecord(value)) {
    throw new Error("Workspace response must be an object");
  }

  const expectedKeys = [
    "contract_version",
    "dataset_count",
    "name",
    "role",
    "run_count",
    "workspace_id",
  ];
  if (
    Object.keys(value).sort().join("|") !== expectedKeys.join("|") ||
    value.contract_version !== "1.0.0" ||
    value.role !== "owner" ||
    typeof value.workspace_id !== "string" ||
    !isUuid(value.workspace_id) ||
    typeof value.name !== "string" ||
    value.name.length === 0 ||
    !isNonNegativeInteger(value.dataset_count) ||
    !isNonNegativeInteger(value.run_count)
  ) {
    throw new Error("Workspace response does not match contract 1.0.0");
  }

  return {
    contract_version: value.contract_version,
    dataset_count: value.dataset_count,
    name: value.name,
    role: value.role,
    run_count: value.run_count,
    workspace_id: value.workspace_id,
  };
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNonNegativeInteger(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

function isUuid(value: string): boolean {
  return /^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
}
