import type { Metadata } from "next";

import {
  SampleEmptyState,
  SampleFailureState,
  SampleResults,
} from "../../components/sample-results";
import { runSampleEvaluation } from "../../lib/sample-evaluation";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  description: "Inspect the deterministic ResolveLab synthetic support-ticket evaluation.",
  title: "Sample evaluation",
};

interface SamplePageProps {
  readonly searchParams?: Promise<Record<string, string | string[] | undefined>>;
}

export default async function SamplePage({ searchParams }: SamplePageProps = {}) {
  const parameters = (await searchParams) ?? {};
  if (parameters.autostart !== "1") {
    return <SampleEmptyState />;
  }

  const result = await runSampleEvaluation();
  if (result.status === "failed") {
    return <SampleFailureState message={result.message} />;
  }
  return <SampleResults report={result.report} />;
}
