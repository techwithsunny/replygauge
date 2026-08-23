"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { SignOutButton } from "./sign-out-button";

type SessionState = "guest" | "signed-in";

interface SessionPayload {
  readonly user?: unknown;
}

export function AuthNavigation() {
  const [sessionState, setSessionState] = useState<SessionState>("guest");

  useEffect(() => {
    const controller = new AbortController();

    void fetch("/api/auth/get-session", {
      cache: "no-store",
      credentials: "same-origin",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) return null;
        return (await response.json()) as SessionPayload | null;
      })
      .then((session) => {
        if (!controller.signal.aborted && session?.user) setSessionState("signed-in");
      })
      .catch(() => {
        // Public navigation remains useful when the session check is unavailable.
      });

    return () => controller.abort();
  }, []);

  if (sessionState === "signed-in") {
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
