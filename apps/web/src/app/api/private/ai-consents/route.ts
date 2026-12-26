import { forwardPrivateApi } from "../../../../lib/private-api";

export const GET = (request: Request) =>
  forwardPrivateApi(request, "/api/v1/ai-consents", { method: "GET" });
