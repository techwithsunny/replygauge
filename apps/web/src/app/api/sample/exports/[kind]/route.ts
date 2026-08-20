import { isSampleExportKind } from "../../../../../lib/exports";
import { apiBaseUrl } from "../../../../../lib/service-endpoints";
import { withServerSpan } from "../../../../../lib/telemetry";

export async function POST(
  request: Request,
  context: { readonly params: Promise<{ readonly kind: string }> },
): Promise<Response> {
  const { kind } = await context.params;
  if (!isSampleExportKind(kind)) {
    return Response.json({ detail: "Unknown sample export type" }, { status: 404 });
  }

  return withServerSpan(
    "web.sample_export.forward",
    { "http.request.method": "POST", "http.route": "/api/v1/sample/exports/{kind}" },
    async () => {
      const apiEndpoint = apiBaseUrl();
      const headers = new Headers({ "content-type": "application/json" });
      const forwardedFor = request.headers.get("x-forwarded-for");
      if (forwardedFor && forwardedFor.length <= 256) {
        headers.set("X-Forwarded-For", forwardedFor);
      }
      try {
        const response = await fetch(`${apiEndpoint}/api/v1/sample/exports/${kind}`, {
          body: "{}",
          cache: "no-store",
          headers,
          method: "POST",
          signal: AbortSignal.timeout(8_000),
        });
        return new Response(await response.text(), {
          headers: { "Cache-Control": "no-store", "Content-Type": "application/json" },
          status: response.status,
        });
      } catch {
        return Response.json(
          { detail: "The sample export service is temporarily unavailable" },
          { status: 503 },
        );
      }
    },
  );
}
