import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { AiConsentList } from "../../components/ai-consent-list";
import { SignOutButton } from "../../components/sign-out-button";
import { getWorkspaceView } from "../../lib/workspace";
import { privatePageMetadata } from "../../lib/seo";

export const dynamic = "force-dynamic";

export const metadata: Metadata = privatePageMetadata({
  description: "Private ReplyGauge evaluation workspace.",
  path: "/workspace",
  title: "Workspace",
});

export default async function WorkspacePage() {
  const view = await getWorkspaceView();
  if (view.status === "unauthenticated") {
    redirect("/sign-in");
  }

  if (view.status === "failed") {
    return (
      <main id="main-content" className="workspace-state shell" tabIndex={-1}>
        <span className="data-label">Private workspace</span>
        <h1>Workspace temporarily unavailable.</h1>
        <p>{view.message} No private data was displayed.</p>
        <div className="action-row">
          <Link className="button button-primary" href="/workspace">
            Try again
          </Link>
          <SignOutButton />
        </div>
      </main>
    );
  }

  const { workspace } = view;
  return (
    <main id="main-content" className="workspace-page shell" tabIndex={-1}>
      <header className="workspace-heading">
        <div>
          <span className="data-label">Private workspace</span>
          <h1>{workspace.name}</h1>
          <p>
            Your private datasets and runs stay behind a workspace authorization check on every API
            request.
          </p>
        </div>
        <div className="workspace-session">
          <span>Access</span>
          <strong>Owner</strong>
        </div>
      </header>

      <section className="workspace-ledger" aria-labelledby="workspace-ledger-title">
        <header>
          <h2 id="workspace-ledger-title">Nothing private has been added yet.</h2>
        </header>
        <dl>
          <div>
            <dt>Private datasets</dt>
            <dd>{workspace.dataset_count}</dd>
          </div>
          <div>
            <dt>Evaluation runs</dt>
            <dd>{workspace.run_count}</dd>
          </div>
          <div>
            <dt>Workspace role</dt>
            <dd>Owner</dd>
          </div>
        </dl>
      </section>

      <AiConsentList />

      <section className="workspace-next" aria-labelledby="workspace-next-title">
        <div>
          <h2 id="workspace-next-title">Upload a synthetic support CSV.</h2>
          <p>
            Test the complete private workflow: upload, validate, map, redact, approve, analyse and
            delete. This public portfolio environment accepts synthetic data only.
          </p>
        </div>
        <Link className="button button-primary" href="/workspace/new">
          Upload a synthetic CSV
        </Link>
      </section>
    </main>
  );
}
