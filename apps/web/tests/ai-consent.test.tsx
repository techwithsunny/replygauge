import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

const session = vi.hoisted(() => ({ headers: new Headers({ cookie: "session=synthetic" }) }));
vi.mock("next/headers", () => ({ headers: async () => session.headers }));
vi.mock("../src/lib/auth-config", () => ({
  getAuth: () => ({
    api: {
      getSession: async () => ({ user: { emailVerified: true } }),
      getToken: async () => ({ token: "synthetic-token" }),
    },
  }),
}));

import { DELETE, GET, POST } from "../src/app/api/private/datasets/[datasetId]/ai-consent/route";
import { AiConsentPanel, type AiConsentReport } from "../src/components/ai-consent";

const consent: AiConsentReport = {
  approved_at: "2026-12-25T09:00:00Z",
  available: true,
  granted: false,
  granted_at: null,
  label: "Yes, send redacted text to Anthropic.",
  statements: ["What is sent: one redacted ticket.", "How long Anthropic keeps it: 30 days."],
  wording_version: "2026-12-25.synthetic",
};

function panel(changes: Partial<AiConsentReport> | null, error = ""): string {
  return renderToStaticMarkup(
    <AiConsentPanel
      consent={changes === null ? null : { ...consent, ...changes }}
      error={error}
      isSaving={false}
      onAgree={() => undefined}
      onWithdraw={() => undefined}
    />,
  );
}

describe("Claude consent panel", () => {
  it("starts unticked, shows every statement, and can't be saved until ticked", () => {
    const html = panel({});

    expect(html).toContain('type="checkbox"');
    expect(html).not.toContain("checked");
    expect(html).toMatch(/<button[^>]*disabled=""[^>]*>Save my choice/);
    for (const text of [consent.label, ...consent.statements]) expect(html).toContain(text);
    expect(html).toContain('href="/privacy#providers"');
  });

  it("asks for nothing while Claude is off or the answer isn't known", () => {
    expect(panel({ available: false })).toBe("");
    expect(panel(null)).toBe("");
    expect(panel(null, "Try again")).toContain('role="alert"');
  });

  it("offers withdrawal after a yes, even if Claude was switched off since", () => {
    for (const available of [true, false]) {
      const html = panel({ available, granted: true, granted_at: "2026-12-25T10:00:00Z" });
      expect(html).toContain("Agreed on 2026-12-25");
      expect(html).toContain(">Withdraw</button>");
      expect(html).not.toContain("checkbox");
    }
  });
});

describe("Claude consent proxy", () => {
  const datasetId = "30000000-0000-4000-8000-000000000003";
  const context = { params: Promise.resolve({ datasetId }) };
  const sent = vi.fn(async () => Response.json(consent));

  function request(method: string, headers: Record<string, string>): Request {
    return new Request("https://replygauge.example.test/api", {
      headers: { cookie: "session=synthetic", ...headers },
      method,
      ...(method === "POST" ? { body: "{}" } : {}),
    });
  }

  afterEach(() => {
    sent.mockClear();
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("reads without an Origin header but changes nothing without the right one", async () => {
    vi.stubGlobal("fetch", sent);
    vi.stubEnv("BETTER_AUTH_URL", "https://replygauge.example.test");

    const sameSite = { "sec-fetch-site": "same-origin" };
    expect((await GET(request("GET", sameSite), context)).status).toBe(200);
    expect(sent).toHaveBeenCalledTimes(1);

    for (const headers of [sameSite, { origin: "https://elsewhere.example.test" }]) {
      expect((await POST(request("POST", headers), context)).status).toBe(403);
      expect((await DELETE(request("DELETE", headers), context)).status).toBe(403);
    }
    expect(sent).toHaveBeenCalledTimes(1);

    const own = { origin: "https://replygauge.example.test" };
    expect((await POST(request("POST", own), context)).status).toBe(200);
    expect((await DELETE(request("DELETE", own), context)).status).toBe(200);
    expect(sent).toHaveBeenCalledTimes(3);
  });
});
