"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { authClient } from "../lib/auth-client";

export function SignOutButton() {
  const router = useRouter();
  const [isPending, setIsPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function signOut(): Promise<void> {
    setIsPending(true);
    setMessage(null);
    try {
      const result = await authClient.signOut();
      if (result.error) {
        setMessage("We could not end this session. Try again before leaving this device.");
        return;
      }
      router.replace("/");
      router.refresh();
    } catch {
      setMessage("We could not end this session. Try again before leaving this device.");
    } finally {
      setIsPending(false);
    }
  }

  return (
    <div className="sign-out-control">
      <button className="text-button" disabled={isPending} onClick={signOut} type="button">
        {isPending ? "Signing out…" : "Sign out"}
      </button>
      <div className="sign-out-message" aria-live="polite">
        {message ? <p role="alert">{message}</p> : null}
      </div>
    </div>
  );
}
