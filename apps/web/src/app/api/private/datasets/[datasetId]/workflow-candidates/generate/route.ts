import { forwardPrivateApi, PRIVATE_API_TIMEOUT_MS } from "../../../../../../../lib/private-api";

export async function POST(
  request: Request,
  context: { params: Promise<{ datasetId: string }> },
): Promise<Response> {
  const { datasetId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(datasetId)) {
    return Response.json({ detail: "Resource not found" }, { status: 404 });
  }
  return forwardPrivateApi(request, `/api/v1/datasets/${datasetId}/workflow-candidates/generate`, {
    body: await request.text(),
    method: "POST",
    timeoutMs: PRIVATE_API_TIMEOUT_MS.analysis,
  });
}
