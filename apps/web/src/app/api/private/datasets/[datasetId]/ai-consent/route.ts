import { forwardPrivateApi } from "../../../../../../lib/private-api";

type Context = { params: Promise<{ datasetId: string }> };

async function forward(request: Request, context: Context, method: "DELETE" | "GET" | "POST") {
  const { datasetId } = await context.params;
  if (!/^[0-9a-f-]{36}$/i.test(datasetId)) {
    return Response.json({ detail: "Resource not found" }, { status: 404 });
  }
  return forwardPrivateApi(request, `/api/v1/datasets/${datasetId}/ai-consent`, {
    method,
    ...(method === "POST" ? { body: await request.text() } : {}),
  });
}

export const GET = (request: Request, context: Context) => forward(request, context, "GET");
export const POST = (request: Request, context: Context) => forward(request, context, "POST");
export const DELETE = (request: Request, context: Context) => forward(request, context, "DELETE");
