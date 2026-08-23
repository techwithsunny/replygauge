import type { Metadata } from "next";

import {
  SampleEmptyState,
  SampleFailureState,
  SampleResults,
} from "../../components/sample-results";
import { runSampleEvaluation } from "../../lib/sample-evaluation";
import { publicPageMetadata } from "../../lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = publicPageMetadata({
  description: "Inspect the deterministic ReplyGauge synthetic support-ticket evaluation.",
  path: "/sample",
  title: "Sample evaluation",
});

interface SamplePageProps {
  readonly searchParams?: Promise<Record<string, string | string[] | undefined>>;
}

const MINIMUM_PROGRESS_DISPLAY_MS = 600;

async function waitForVisibleProgress(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, MINIMUM_PROGRESS_DISPLAY_MS));
}

export default async function SamplePage({ searchParams }: SamplePageProps = {}) {
  const parameters = (await searchParams) ?? {};
  if (parameters.autostart !== "1") {
    return <SampleEmptyState />;
  }

  const [result] = await Promise.all([runSampleEvaluation(), waitForVisibleProgress()]);
  if (result.status === "failed") {
    return <SampleFailureState message={result.message} />;
  }
  return <SampleResults report={result.report} />;
}
