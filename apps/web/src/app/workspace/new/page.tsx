import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { UploadWizard } from "../../../components/upload-wizard";
import { getWorkspaceView } from "../../../lib/workspace";
import { privatePageMetadata } from "../../../lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = privatePageMetadata({
  description: "Privately upload, validate, redact, and analyse a synthetic support-ticket CSV.",
  path: "/workspace/new",
  title: "Upload synthetic CSV",
});

export default async function NewDatasetPage() {
  const view = await getWorkspaceView();
  if (view.status === "unauthenticated") redirect("/sign-in");

  if (view.status === "failed") {
    return (
      <main id="main-content" className="workspace-state shell" tabIndex={-1}>
        <span className="data-label">Private workspace</span>
        <h1>Upload workspace unavailable.</h1>
        <p>{view.message} No file was selected or transferred.</p>
        <Link className="button button-primary" href="/workspace">
          Return to workspace
        </Link>
      </main>
    );
  }

  return (
    <main id="main-content" className="upload-page shell" tabIndex={-1}>
      <header className="upload-page-heading">
        <div>
          <span className="data-label">Private workspace · ingestion</span>
          <h1>Upload and inspect your CSV before analysis.</h1>
          <p>
            Start with synthetic ticket data. ReplyGauge validates structure, maps fields, redacts
            the content, and requires your approval before analysis.
          </p>
        </div>
        <Link className="text-link" href="/workspace">
          Back to workspace
        </Link>
      </header>
      <UploadWizard />
    </main>
  );
}
