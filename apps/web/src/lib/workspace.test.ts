import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const authApi = vi.hoisted(() => ({
  getSession: vi.fn(),
  getToken: vi.fn(),
}));

vi.mock("next/headers", () => ({ headers: vi.fn(async () => new Headers()) }));
vi.mock("./auth-config", () => ({ getAuth: () => ({ api: authApi }) }));

import { getWorkspaceView } from "./workspace";

describe("workspace server boundary", () => {
  beforeEach(() => {
    authApi.getSession.mockResolvedValue({ user: { id: "synthetic-owner" } });
    authApi.getToken.mockResolvedValue({ token: "signed-test-token" });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.clearAllMocks();
  });

  it("does not call the API without an authenticated session", async () => {
    authApi.getSession.mockResolvedValue(null);
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(getWorkspaceView()).resolves.toEqual({ status: "unauthenticated" });
    expect(authApi.getToken).not.toHaveBeenCalled();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("accepts the exact workspace contract", async () => {
    const workspace = {
      contract_version: "1.0.0",
      dataset_count: 0,
      name: "ResolveLab workspace",
      role: "owner",
      run_count: 0,
      workspace_id: "10000000-0000-4000-8000-000000000001",
    };
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response(JSON.stringify(workspace), { status: 200 })),
    );

    await expect(getWorkspaceView()).resolves.toEqual({ status: "authenticated", workspace });
  });

  it("fails closed when the API returns an expanded contract", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({
              contract_version: "1.0.0",
              dataset_count: 0,
              name: "ResolveLab workspace",
              private_ticket_text: "must never reach the page",
              role: "owner",
              run_count: 0,
              workspace_id: "10000000-0000-4000-8000-000000000001",
            }),
            { status: 200 },
          ),
      ),
    );

    await expect(getWorkspaceView()).resolves.toEqual({
      status: "failed",
      message: "Your session is active, but the private workspace service is unavailable.",
    });
  });
});
