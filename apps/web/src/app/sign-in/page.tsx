import type { Metadata } from "next";

import { AuthForm } from "../../components/auth-form";
import { privatePageMetadata } from "../../lib/seo";

export const metadata: Metadata = privatePageMetadata({
  description: "Sign in to an isolated ReplyGauge workspace.",
  path: "/sign-in",
  title: "Sign in",
});

export const dynamic = "force-dynamic";

interface SignInPageProps {
  readonly searchParams?: Promise<Record<string, string | string[] | undefined>>;
}

export default async function SignInPage({ searchParams }: SignInPageProps = {}) {
  const parameters = (await searchParams) ?? {};
  const initialMode = parameters.mode === "sign-up" ? "sign-up" : "sign-in";
  const googleEnabled = Boolean(
    process.env.GOOGLE_CLIENT_ID?.trim() && process.env.GOOGLE_CLIENT_SECRET?.trim(),
  );

  return (
    <main id="main-content" className="auth-page shell" tabIndex={-1}>
      <section className="auth-intro" aria-labelledby="auth-title">
        <span className="data-label">Private workspace</span>
        <h1 id="auth-title">Keep private evaluation work inside one ownership boundary.</h1>
        <p>
          Sign in before ReplyGauge creates or reads any user-owned dataset or run. Workspace
          membership is checked again by the API for every private query.
        </p>

        <dl className="auth-boundaries" aria-label="Workspace security boundaries">
          <div>
            <dt>Public sample</dt>
            <dd>Anonymous and synthetic</dd>
          </div>
          <div>
            <dt>Private work</dt>
            <dd>Authenticated and workspace-scoped</dd>
          </div>
          <div>
            <dt>API identity</dt>
            <dd>Short-lived signed token</dd>
          </div>
        </dl>
      </section>

      <section className="auth-panel" aria-label="Workspace access">
        <header>
          <h2>Access your private workspace</h2>
          <p>Identity stays separate from workspace authorization and private evaluation data.</p>
        </header>
        <AuthForm googleEnabled={googleEnabled} initialMode={initialMode} />
      </section>
    </main>
  );
}
