"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { authClient } from "../lib/auth-client";

interface SignOutButtonProps {
  readonly variant?: "default" | "navigation";
}

export function SignOutButton({ variant = "default" }: SignOutButtonProps) {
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
    <div className={`sign-out-control sign-out-control-${variant}`}>
      <button
        className={variant === "navigation" ? "nav-sign-out" : "text-button"}
        disabled={isPending}
        onClick={signOut}
        type="button"
      >
        {isPending ? "Signing out…" : "Sign out"}
      </button>
      <div className="sign-out-message" aria-live="polite">
        {message ? <p role="alert">{message}</p> : null}
      </div>
    </div>
  );
}
