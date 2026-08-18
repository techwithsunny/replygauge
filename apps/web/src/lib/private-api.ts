import { headers } from "next/headers";

import { getAuth } from "./auth-config";
import { withServerSpan } from "./telemetry";

export async function forwardPrivateApi(
  path: string,
  init: {
    readonly body?: string;
    readonly idempotencyKey?: string;
    readonly method: "DELETE" | "POST";
  },
): Promise<Response> {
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
  },
): Promise<Response> {
  const requestHeaders = await headers();
  const auth = getAuth();
  const session = await auth.api.getSession({ headers: requestHeaders });
  if (!session) {
    return Response.json({ detail: "Authentication required" }, { status: 401 });
  }

  const access = await auth.api.getToken({ headers: requestHeaders });
  if (!access?.token) {
    return Response.json({ detail: "Authentication required" }, { status: 401 });
  }

  const apiBaseUrl = process.env.RESOLVELAB_API_BASE_URL ?? "http://127.0.0.1:8000";
  const outboundHeaders = new Headers({
    Authorization: `Bearer ${access.token}`,
    "Content-Type": "application/json",
  });
  if (init.idempotencyKey) {
    outboundHeaders.set("Idempotency-Key", init.idempotencyKey);
  }

  try {
    const requestInit: RequestInit = {
      cache: "no-store",
      headers: outboundHeaders,
      method: init.method,
      signal: AbortSignal.timeout(12_000),
    };
    if (init.body !== undefined) requestInit.body = init.body;
    const response = await fetch(`${apiBaseUrl}${path}`, requestInit);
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
