import { isFailureScenario } from "../../../../../lib/failure-lab";
import { withServerSpan } from "../../../../../lib/telemetry";

export async function POST(
  _request: Request,
  context: { readonly params: Promise<{ readonly scenario: string }> },
): Promise<Response> {
  const { scenario } = await context.params;
  if (!isFailureScenario(scenario)) {
    return Response.json({ detail: "Unknown synthetic failure scenario" }, { status: 404 });
  }
  return withServerSpan(
    "web.failure_lab.forward",
    { "http.request.method": "POST", "http.route": "/api/v1/sample/failure-scenarios/{scenario}" },
    async () => {
      const apiBaseUrl = process.env.RESOLVELAB_API_BASE_URL ?? "http://127.0.0.1:8000";
      try {
        const response = await fetch(`${apiBaseUrl}/api/v1/sample/failure-scenarios/${scenario}`, {
          cache: "no-store",
          method: "POST",
          signal: AbortSignal.timeout(8_000),
        });
        return new Response(await response.text(), {
          headers: { "Cache-Control": "no-store", "Content-Type": "application/json" },
          status: response.status,
        });
      } catch {
        return Response.json(
          { detail: "The synthetic failure lab is temporarily unavailable" },
          { status: 503 },
        );
      }
    },
  );
}
