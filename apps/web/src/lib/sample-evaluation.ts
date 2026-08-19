import { isSampleEvaluationReport, type SampleEvaluationReport } from "@resolvelab/contracts";

import { withServerSpan } from "./telemetry";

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
  const apiBaseUrl = process.env.RESOLVELAB_API_BASE_URL ?? "http://127.0.0.1:8000";

  try {
    const response = await fetch(`${apiBaseUrl}/api/v1/sample/runs`, {
      body: "{}",
      cache: "no-store",
      headers: { "content-type": "application/json" },
      method: "POST",
      signal: AbortSignal.timeout(8_000),
    });
    if (!response.ok) {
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
