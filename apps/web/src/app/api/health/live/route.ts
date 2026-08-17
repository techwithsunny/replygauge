import type { HealthResponse } from "@resolvelab/contracts";

export function GET(): Response {
  const body: HealthResponse = {
    dependencies: [],
    service: "web",
    status: "ok",
    version: "0.1.0",
  };

  return Response.json(body, {
    headers: { "Cache-Control": "no-store" },
  });
}
