"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import { authClient } from "../lib/auth-client";

type AuthMode = "sign-in" | "sign-up";

interface AuthFormProps {
  readonly initialMode: AuthMode;
}

export function AuthForm({ initialMode }: AuthFormProps) {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [message, setMessage] = useState<string | null>(null);
  const [isPending, setIsPending] = useState(false);
  const isSignUp = mode === "sign-up";

  async function submit(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setIsPending(true);
    setMessage(null);

    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const password = String(form.get("password") ?? "");

    try {
      const result = isSignUp
        ? await authClient.signUp.email({
            callbackURL: "/workspace",
            email,
            name: String(form.get("name") ?? "").trim(),
            password,
          })
        : await authClient.signIn.email({ callbackURL: "/workspace", email, password });

      if (result.error) {
        if (!isSignUp && result.error.code === "EMAIL_NOT_VERIFIED") {
          setMessage("Check your email and use the verification link before signing in.");
          return;
        }
        setMessage(
          isSignUp
            ? "We could not create that account. Try signing in, or use a different address."
            : "Email or password not recognized. Check both fields and try again.",
        );
        return;
      }

      if (isSignUp) {
        setMessage(
          "Check your email for a one-hour verification link. Verify the address, then sign in to upload synthetic data.",
        );
        return;
      }
      router.replace("/workspace");
      router.refresh();
    } catch {
      setMessage("Authentication is temporarily unavailable. Check the local stack and try again.");
    } finally {
      setIsPending(false);
    }
  }

  function changeMode(nextMode: AuthMode): void {
    setMode(nextMode);
    setMessage(null);
  }

  return (
    <div className="auth-form-wrap">
      <div className="auth-mode-switch" aria-label="Authentication mode">
        <button
          aria-pressed={!isSignUp}
          disabled={isPending}
          onClick={() => changeMode("sign-in")}
          type="button"
        >
          Sign in
        </button>
        <button
          aria-pressed={isSignUp}
          disabled={isPending}
          onClick={() => changeMode("sign-up")}
          type="button"
        >
          Create account
        </button>
      </div>

      <form className="auth-form" onSubmit={submit}>
        {isSignUp ? (
          <label>
            <span>Name</span>
            <input
              autoComplete="name"
              disabled={isPending}
              maxLength={100}
              name="name"
              required
              type="text"
            />
          </label>
        ) : null}

        <label>
          <span>Email</span>
          <input
            autoCapitalize="none"
            autoComplete="email"
            disabled={isPending}
            inputMode="email"
            maxLength={320}
            name="email"
            required
            spellCheck={false}
            type="email"
          />
        </label>

        <label>
          <span>Password</span>
          <input
            autoComplete={isSignUp ? "new-password" : "current-password"}
            disabled={isPending}
            maxLength={128}
            minLength={12}
            name="password"
            required
            type="password"
          />
          <small>{isSignUp ? "Use 12–128 characters." : "At least 12 characters."}</small>
        </label>

        <div className="auth-message" aria-live="polite">
          {message ? <p role="alert">{message}</p> : null}
        </div>

        <button className="button button-primary auth-submit" disabled={isPending} type="submit">
          {isPending ? "Checking…" : isSignUp ? "Create private workspace" : "Open workspace"}
        </button>
      </form>

      <p className="auth-local-note">
        Email verification is required before uploads. Local development needs the documented email
        transport or a test-only verified fixture. The public sample remains available without an
        account.
      </p>
      <Link className="text-link" href="/sample?autostart=1" prefetch={false}>
        Continue with synthetic sample data
      </Link>
    </div>
  );
}
