"use client";

import Link from "next/link";

import { authClient } from "../lib/auth-client";
import { SignOutButton } from "./sign-out-button";

export function AuthNavigation() {
  const { data: session } = authClient.useSession();

  if (session?.user) {
    return (
      <div className="auth-navigation" aria-label="Signed-in account actions">
        <Link href="/workspace">Workspace</Link>
        <SignOutButton variant="navigation" />
      </div>
    );
  }

  return (
    <div className="auth-navigation" aria-label="Account access">
      <Link href="/sign-in">Sign in</Link>
      <Link className="nav-action" href="/sign-in?mode=sign-up">
        Sign up
      </Link>
    </div>
  );
}
