import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

import { POST } from "../src/app/api/events/route";
import { UsefulnessRatingPanel } from "../src/components/usefulness-rating";
import { launchEvent, trackLaunchEvent } from "../src/lib/launch-events";

const APP_ORIGIN = "https://app.replygauge.example";

function eventRequest(
  body: unknown,
  origin = APP_ORIGIN,
  cookie = "replygauge_consent=analytics",
): Request {
  return new Request(`${APP_ORIGIN}/api/events`, {
    body: JSON.stringify(body),
    headers: {
      "content-type": "application/json",
      cookie,
      origin,
      "sec-fetch-site": origin === APP_ORIGIN ? "same-origin" : "cross-site",
    },
    method: "POST",
  });
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete process.env.BETTER_AUTH_URL;
  delete process.env.RESOLVELAB_API_BASE_URL;
});

describe("launch-event contract and client", () => {
  it("constructs only allowlisted payload shapes", () => {
    expect(launchEvent("sample_started")).toEqual({
      contract_version: "1.0.0",
      event_name: "sample_started",
      rating: null,
    });
    expect(launchEvent("usefulness_rated", "partly").rating).toBe("partly");
    expect(() => launchEvent("sample_completed", "yes")).toThrow("Invalid launch event");
  });

  it("sends an exact, identifier-free event and fails without affecting the product", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response(null, { status: 202 }))
      .mockRejectedValueOnce(new Error("offline"));
    vi.stubGlobal("fetch", fetchMock);

    const allowedCookie = "replygauge_consent=analytics";
    await expect(trackLaunchEvent("brief_exported", null, allowedCookie)).resolves.toBe(true);
    await expect(trackLaunchEvent("run_failed", null, allowedCookie)).resolves.toBe(false);

    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(String(init.body))).toEqual({
      contract_version: "1.0.0",
      event_name: "brief_exported",
      rating: null,
    });
    expect(String(init.body)).not.toMatch(/filename|ticket|prompt|user|session/i);
  });

  it("does not send optional events before consent", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      trackLaunchEvent("sample_started", null, "replygauge_consent=essential"),
    ).resolves.toBe(false);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("same-origin launch-event proxy", () => {
  it("forwards a valid event and returns no response body", async () => {
    process.env.BETTER_AUTH_URL = APP_ORIGIN;
    process.env.RESOLVELAB_API_BASE_URL = "http://api.internal:8000";
    const fetchMock = vi.fn().mockResolvedValue(new Response(null, { status: 202 }));
    vi.stubGlobal("fetch", fetchMock);

    const response = await POST(eventRequest(launchEvent("delete_completed")));

    expect(response.status).toBe(202);
    expect(await response.text()).toBe("");
    expect(fetchMock).toHaveBeenCalledWith(
      "http://api.internal:8000/api/v1/product-events",
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("rejects cross-origin, oversized, and private fields before forwarding", async () => {
    process.env.BETTER_AUTH_URL = APP_ORIGIN;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const crossOrigin = await POST(
      eventRequest(launchEvent("sample_started"), "https://attacker.example"),
    );
    const privateField = await POST(
      eventRequest({ ...launchEvent("upload_flow_completed"), filename: "private.csv" }),
    );
    const oversized = await POST(
      eventRequest({ ...launchEvent("run_failed"), padding: "x".repeat(300) }),
    );

    expect(crossOrigin.status).toBe(403);
    expect(privateField.status).toBe(400);
    expect(oversized.status).toBe(413);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("rejects optional events when the request has no analytics consent", async () => {
    process.env.BETTER_AUTH_URL = APP_ORIGIN;
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const response = await POST(eventRequest(launchEvent("sample_started"), APP_ORIGIN, ""));

    expect(response.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe("usefulness feedback", () => {
  it("offers one bounded question with no free-text field", () => {
    const html = renderToStaticMarkup(<UsefulnessRatingPanel />);

    expect(html).toContain("Did this report change what you would automate?");
    expect(html).toContain(">Yes<");
    expect(html).toContain(">Partly<");
    expect(html).toContain(">Not yet<");
    expect(html).toContain("No comment box, account identifier, or report content is collected");
    expect(html).not.toContain("textarea");
    expect(html).not.toContain('type="text"');
  });
});
