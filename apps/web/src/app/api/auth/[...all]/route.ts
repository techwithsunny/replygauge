import { toNextJsHandler } from "better-auth/next-js";

import { getAuth } from "../../../../lib/auth-config";

function handlers(): ReturnType<typeof toNextJsHandler> {
  return toNextJsHandler(getAuth());
}

export function GET(request: Request): Promise<Response> {
  return handlers().GET(request);
}

export function POST(request: Request): Promise<Response> {
  return handlers().POST(request);
}
