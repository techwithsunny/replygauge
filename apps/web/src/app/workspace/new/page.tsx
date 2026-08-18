import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { UploadWizard } from "../../../components/upload-wizard";
import { getWorkspaceView } from "../../../lib/workspace";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  description: "Privately upload and validate a synthetic support-ticket CSV.",
  title: "Validate synthetic CSV",
};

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
          <h1>Inspect the export before analysis.</h1>
          <p>
            Validate structure, limits and canonical column mapping without routing the file body
            through the web application.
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
