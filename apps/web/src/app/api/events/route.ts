import { isLaunchEventContract } from "@resolvelab/contracts";

import { allowsAnonymousUsage } from "../../../lib/cookie-consent";
import { isTrustedMutationRequest } from "../../../lib/request-security";
import { apiBaseUrl } from "../../../lib/service-endpoints";
import { withServerSpan } from "../../../lib/telemetry";

const MAXIMUM_EVENT_BYTES = 256;

export async function POST(request: Request): Promise<Response> {
  if (!isTrustedMutationRequest(request, process.env.BETTER_AUTH_URL)) {
    return Response.json({ detail: "Request origin is not allowed" }, { status: 403 });
  }
  if (!allowsAnonymousUsage(request.headers.get("cookie") ?? "")) {
    return Response.json({ detail: "Anonymous usage measurement is not allowed" }, { status: 403 });
  }
  const contentType = request.headers.get("content-type")?.split(";", 1)[0]?.trim().toLowerCase();
  if (contentType !== "application/json") {
    return Response.json({ detail: "Content-Type must be application/json" }, { status: 415 });
  }
  const declaredLength = Number(request.headers.get("content-length") ?? "0");
  if (Number.isFinite(declaredLength) && declaredLength > MAXIMUM_EVENT_BYTES) {
    return Response.json({ detail: "Event payload is too large" }, { status: 413 });
  }

  const rawBody = await request.text();
  if (new TextEncoder().encode(rawBody).byteLength > MAXIMUM_EVENT_BYTES) {
    return Response.json({ detail: "Event payload is too large" }, { status: 413 });
  }
  let payload: unknown;
  try {
    payload = JSON.parse(rawBody) as unknown;
  } catch {
    return Response.json({ detail: "Event payload is not valid JSON" }, { status: 400 });
  }
  if (!isLaunchEventContract(payload)) {
    return Response.json({ detail: "Event payload does not match the allowlist" }, { status: 400 });
  }

  return withServerSpan(
    "web.product_event.forward",
    { "http.request.method": "POST", "http.route": "/api/v1/product-events" },
    async () => {
      const outboundHeaders = new Headers({ "content-type": "application/json" });
      const forwardedFor = request.headers.get("x-forwarded-for");
      if (forwardedFor && forwardedFor.length <= 256) {
        outboundHeaders.set("X-Forwarded-For", forwardedFor);
      }
      try {
        const response = await fetch(`${apiBaseUrl()}/api/v1/product-events`, {
          body: JSON.stringify(payload),
          cache: "no-store",
          headers: outboundHeaders,
          method: "POST",
          signal: AbortSignal.timeout(3_000),
        });
        if (response.status === 202) {
          return new Response(null, {
            headers: { "Cache-Control": "no-store" },
            status: 202,
          });
        }
        if (response.status === 429) {
          return Response.json(
            { detail: "Launch event rate limit reached" },
            {
              headers: {
                "Cache-Control": "no-store",
                "Retry-After": response.headers.get("retry-after") ?? "60",
              },
              status: 429,
            },
          );
        }
        return Response.json(
          { detail: "Launch event service is temporarily unavailable" },
          { headers: { "Cache-Control": "no-store" }, status: 503 },
        );
      } catch {
        return Response.json(
          { detail: "Launch event service is temporarily unavailable" },
          { headers: { "Cache-Control": "no-store" }, status: 503 },
        );
      }
    },
  );
}
