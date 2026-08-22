import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import StatusPage from "../src/app/status/page";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("service status page", () => {
  it("translates readiness data into a human-readable operational ledger", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        Response.json({
          dependencies: [
            { name: "postgres", status: "available" },
            { name: "temporal", status: "available" },
            { name: "object_store", status: "available" },
          ],
          service: "api",
          status: "ok",
          version: "0.1.0",
        }),
      ),
    );

    const html = renderToStaticMarkup(await StatusPage());

    expect(html).toContain("All core systems operational");
    expect(html).toContain("Website and sign-in");
    expect(html).toContain("Evaluation and workspace API");
    expect(html).toContain("Workspace database");
    expect(html).toContain("Durable workflow engine");
    expect(html).toContain("Private file storage");
    expect(html).not.toContain("127.0.0.1");
  });

  it("fails closed without exposing an infrastructure error", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("synthetic unavailable")));

    const html = renderToStaticMarkup(await StatusPage());

    expect(html).toContain("Some services are degraded");
    expect(html).toContain("Evaluation and workspace API");
    expect(html).not.toContain("synthetic unavailable");
  });
});
