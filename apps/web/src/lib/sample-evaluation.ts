import { isSampleEvaluationReport, type SampleEvaluationReport } from "@resolvelab/contracts";
import { headers } from "next/headers";

import { withServerSpan } from "./telemetry";
import { apiBaseUrl } from "./service-endpoints";

export type SampleEvaluationResult =
  | { readonly status: "complete"; readonly report: SampleEvaluationReport }
  | { readonly status: "failed"; readonly message: string };

export async function runSampleEvaluation(): Promise<SampleEvaluationResult> {
  return withServerSpan(
    "web.sample.evaluate",
    { "http.request.method": "POST", "http.route": "/api/v1/sample/runs" },
    runSampleEvaluationRequest,
  );
}

async function runSampleEvaluationRequest(): Promise<SampleEvaluationResult> {
  const apiEndpoint = apiBaseUrl();
  const outboundHeaders = new Headers({ "content-type": "application/json" });
  try {
    const requestHeaders = await headers();
    const forwardedFor = requestHeaders.get("x-forwarded-for");
    if (forwardedFor && forwardedFor.length <= 256) {
      outboundHeaders.set("X-Forwarded-For", forwardedFor);
    }
  } catch {
    // Unit callers have no Next.js request context; the API uses its observed address.
  }

  try {
    const response = await fetch(`${apiEndpoint}/api/v1/sample/runs`, {
      body: "{}",
      cache: "no-store",
      headers: outboundHeaders,
      method: "POST",
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
      if (response.status === 429) {
        return {
          status: "failed",
          message: "The public sample has reached a safety limit. Wait, then retry.",
        };
      }
      if (response.status === 503) {
        return {
          status: "failed",
          message: "The public sample is temporarily paused. Try again later.",
        };
      }
      return {
        status: "failed",
        message: "The local evaluator did not complete this sample run.",
      };
    }

    const payload: unknown = await response.json();
    if (!isSampleEvaluationReport(payload)) {
      return {
        status: "failed",
        message: "The evaluator returned a report ResolveLab could not safely validate.",
      };
    }
    return { status: "complete", report: payload };
  } catch {
    return {
      status: "failed",
      message: "The local evaluator is not available yet. Check the development stack and retry.",
    };
  }
}
