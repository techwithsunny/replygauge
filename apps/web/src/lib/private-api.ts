import { headers } from "next/headers";

import { getAuth } from "./auth-config";
import { isTrustedMutationRequest } from "./request-security";
import { apiBaseUrl } from "./service-endpoints";
import { withServerSpan } from "./telemetry";

export async function forwardPrivateApi(
  request: Request,
  path: string,
  init: {
    readonly body?: string;
    readonly idempotencyKey?: string;
    readonly method: "DELETE" | "POST";
    readonly requireVerifiedEmail?: boolean;
  },
): Promise<Response> {
  if (!isTrustedMutationRequest(request, process.env.BETTER_AUTH_URL)) {
    return Response.json({ detail: "Request origin is not allowed" }, { status: 403 });
  }
  return withServerSpan(
    "web.private_api.forward",
    { "http.request.method": init.method, "http.route": "private_api_proxy" },
    () => forwardAuthenticatedRequest(path, init),
  );
}

async function forwardAuthenticatedRequest(
  path: string,
  init: {
    readonly body?: string;
    readonly idempotencyKey?: string;
    readonly method: "DELETE" | "POST";
    readonly requireVerifiedEmail?: boolean;
  },
): Promise<Response> {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) {
    return Response.json({ detail: "Authentication required" }, { status: 401 });
  }
  if (init.requireVerifiedEmail && !session.user.emailVerified) {
    return Response.json({ detail: "Verify your email before uploading data" }, { status: 403 });
  }

  const access = await auth.api.getToken({ headers: requestHeaders });
  if (!access?.token) {
    return Response.json({ detail: "Authentication required" }, { status: 401 });
  }

  const apiEndpoint = apiBaseUrl();
  const outboundHeaders = new Headers({
    Authorization: `Bearer ${access.token}`,
    "Content-Type": "application/json",
  });
  if (init.idempotencyKey) {
    outboundHeaders.set("Idempotency-Key", init.idempotencyKey);
  }
  const forwardedFor = requestHeaders.get("x-forwarded-for");
  if (forwardedFor && forwardedFor.length <= 256) {
    outboundHeaders.set("X-Forwarded-For", forwardedFor);
  }

  try {
    const requestInit: RequestInit = {
      cache: "no-store",
      headers: outboundHeaders,
      method: init.method,
      signal: AbortSignal.timeout(12_000),
    };
    if (init.body !== undefined) requestInit.body = init.body;
    const response = await fetch(`${apiEndpoint}${path}`, requestInit);
    return new Response(await response.text(), {
      headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
      status: response.status,
    });
  } catch {
    return Response.json(
      { detail: "The private workspace service is temporarily unavailable" },
      { status: 503 },
    );
  }
}
