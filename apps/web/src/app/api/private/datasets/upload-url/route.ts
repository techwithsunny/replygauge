import { forwardPrivateApi } from "../../../../../lib/private-api";

export async function POST(request: Request): Promise<Response> {
  const idempotencyKey = request.headers.get("Idempotency-Key");
  if (!idempotencyKey) {
    return Response.json({ detail: "Idempotency-Key required" }, { status: 400 });
  }
  return forwardPrivateApi("/api/v1/datasets/upload-url", {
    body: await request.text(),
    idempotencyKey,
    method: "POST",
  });
}
