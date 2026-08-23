"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";

import { authClient } from "../lib/auth-client";

type AuthMode = "sign-in" | "sign-up";
type AuthStage = "credentials" | "verify-email";
type MessageTone = "error" | "status";

interface AuthMessage {
  readonly text: string;
  readonly tone: MessageTone;
}

interface AuthFormProps {
  readonly googleEnabled?: boolean;
  readonly initialMode: AuthMode;
}

function otpErrorMessage(code: string | undefined): string {
  if (code === "OTP_EXPIRED") return "That code expired. Request a new code and try again.";
  if (code === "TOO_MANY_ATTEMPTS") {
    return "That code is no longer valid after three attempts. Request a new code.";
  }
  return "That code was not recognized. Check all six digits and try again.";
}

export function AuthForm({ googleEnabled = false, initialMode }: AuthFormProps) {
  const router = useRouter();
  const [mode, setMode] = useState<AuthMode>(initialMode);
  const [stage, setStage] = useState<AuthStage>("credentials");
  const [email, setEmail] = useState("");
  const [pendingEmail, setPendingEmail] = useState("");
  const [message, setMessage] = useState<AuthMessage | null>(null);
  const [isPending, setIsPending] = useState(false);
  const isSignUp = mode === "sign-up";

  async function submitCredentials(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setIsPending(true);
    setMessage(null);

    const form = new FormData(event.currentTarget);
    const normalizedEmail = email.trim();
    const password = String(form.get("password") ?? "");

    try {
      const result = isSignUp
        ? await authClient.signUp.email({
            callbackURL: "/workspace",
            email: normalizedEmail,
            name: String(form.get("name") ?? "").trim(),
            password,
          })
        : await authClient.signIn.email({
            callbackURL: "/workspace",
            email: normalizedEmail,
            password,
          });

      if (result.error) {
        if (!isSignUp && result.error.code === "EMAIL_NOT_VERIFIED") {
          setPendingEmail(normalizedEmail);
          setStage("verify-email");
          setMessage({
            text: "We sent a fresh six-digit code. It expires in five minutes.",
            tone: "status",
          });
          return;
        }
        setMessage({
          text: isSignUp
            ? "We could not create that account. Try signing in, or use a different address."
            : "Email or password not recognized. Check both fields and try again.",
          tone: "error",
        });
        return;
      }

      if (isSignUp) {
        setPendingEmail(normalizedEmail);
        setStage("verify-email");
        setMessage({
          text: "Enter the six-digit code we sent. It expires in five minutes.",
          tone: "status",
        });
        return;
      }
      router.replace("/workspace");
      router.refresh();
    } catch {
      setMessage({
        text: "Authentication is temporarily unavailable. Wait a moment and try again.",
        tone: "error",
      });
    } finally {
      setIsPending(false);
    }
  }

  async function verifyEmail(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    setIsPending(true);
    setMessage(null);
    const form = new FormData(event.currentTarget);
    const otp = String(form.get("otp") ?? "").trim();

    try {
      const result = await authClient.emailOtp.verifyEmail({ email: pendingEmail, otp });
      if (result.error) {
        setMessage({ text: otpErrorMessage(result.error.code), tone: "error" });
        return;
      }
      setMode("sign-in");
      setStage("credentials");
      setMessage({
        text: "Email verified. Sign in with your password to open your workspace.",
        tone: "status",
      });
    } catch {
      setMessage({
        text: "We could not verify that code. Check your connection and try again.",
        tone: "error",
      });
    } finally {
      setIsPending(false);
    }
  }

  async function resendCode(): Promise<void> {
    setIsPending(true);
    setMessage(null);
    try {
      const result = await authClient.emailOtp.sendVerificationOtp({
        email: pendingEmail,
        type: "email-verification",
      });
      setMessage(
        result.error
          ? {
              text: "A new code could not be sent yet. Wait a moment and try again.",
              tone: "error",
            }
          : { text: "A new six-digit code was sent. It expires in five minutes.", tone: "status" },
      );
    } catch {
      setMessage({
        text: "A new code could not be sent. Check your connection and try again.",
        tone: "error",
      });
    } finally {
      setIsPending(false);
    }
  }

  function changeMode(nextMode: AuthMode): void {
    setMode(nextMode);
    setStage("credentials");
    setPendingEmail("");
    setMessage(null);
  }

  function editEmail(): void {
    setStage("credentials");
    setPendingEmail("");
    setMessage(null);
  }

  async function continueWithGoogle(): Promise<void> {
    setIsPending(true);
    setMessage(null);
    try {
      const result = await authClient.signIn.social({
        callbackURL: "/workspace",
        errorCallbackURL: "/sign-in?error=google",
        provider: "google",
      });
      if (result?.error) {
        setMessage({
          text: "Google sign-in could not start. Try email access or retry in a moment.",
          tone: "error",
        });
        setIsPending(false);
      }
    } catch {
      setMessage({
        text: "Google sign-in is temporarily unavailable. Try email access instead.",
        tone: "error",
      });
      setIsPending(false);
    }
  }

  return (
    <div className="auth-form-wrap">
      {stage === "credentials" ? (
        <>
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

          {googleEnabled ? (
            <>
              <button
                className="auth-social-button"
                disabled={isPending}
                onClick={() => void continueWithGoogle()}
                type="button"
              >
                <GoogleMark />
                Continue with Google
              </button>
              <div className="auth-divider" aria-hidden="true">
                <span>or use email</span>
              </div>
            </>
          ) : null}

          <form className="auth-form" onSubmit={submitCredentials}>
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
                onChange={(event) => setEmail(event.currentTarget.value)}
                required
                spellCheck={false}
                type="email"
                value={email}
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

            <AuthMessage message={message} />

            <button
              className="button button-primary auth-submit"
              disabled={isPending}
              type="submit"
            >
              {isPending ? "Checking…" : isSignUp ? "Create private workspace" : "Open workspace"}
            </button>
          </form>
        </>
      ) : (
        <div className="auth-otp-step">
          <div className="auth-otp-context">
            <span>Verification code sent to</span>
            <strong>{pendingEmail}</strong>
          </div>
          <form className="auth-form" onSubmit={verifyEmail}>
            <label>
              <span>Six-digit code</span>
              <input
                aria-describedby="otp-help"
                autoComplete="one-time-code"
                autoFocus
                disabled={isPending}
                inputMode="numeric"
                maxLength={6}
                minLength={6}
                name="otp"
                pattern="[0-9]{6}"
                required
                type="text"
              />
              <small id="otp-help">
                The code expires after five minutes and three failed attempts.
              </small>
            </label>

            <AuthMessage message={message} />

            <button
              className="button button-primary auth-submit"
              disabled={isPending}
              type="submit"
            >
              {isPending ? "Verifying…" : "Verify email"}
            </button>
          </form>
          <div className="auth-otp-actions">
            <button
              className="text-button"
              disabled={isPending}
              onClick={() => void resendCode()}
              type="button"
            >
              Send a new code
            </button>
            <button className="text-button" disabled={isPending} onClick={editEmail} type="button">
              Use a different email
            </button>
          </div>
        </div>
      )}

      <p className="auth-local-note">
        A verified email is required before private uploads. ReplyGauge uses essential security and
        session cookies for account access; the public synthetic sample remains account-free.
      </p>
      <Link className="text-link" href="/sample?autostart=1" prefetch={false}>
        Continue with synthetic sample data
      </Link>
    </div>
  );
}

function GoogleMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 24 24">
      <path
        d="M21.6 12.23c0-.71-.06-1.4-.18-2.06H12v3.9h5.38a4.6 4.6 0 0 1-2 3.02v2.54h3.24c1.9-1.75 2.98-4.33 2.98-7.4Z"
        fill="#4285f4"
      />
      <path
        d="M12 22c2.7 0 4.98-.9 6.63-2.42l-3.24-2.53c-.9.6-2.05.96-3.39.96-2.61 0-4.82-1.77-5.61-4.14H3.04v2.61A10 10 0 0 0 12 22Z"
        fill="#34a853"
      />
      <path
        d="M6.39 13.87A6.02 6.02 0 0 1 6.07 12c0-.65.11-1.28.32-1.87V7.52H3.04A10 10 0 0 0 2 12c0 1.61.38 3.13 1.04 4.48l3.35-2.61Z"
        fill="#fbbc05"
      />
      <path
        d="M12 5.99c1.47 0 2.8.5 3.84 1.5l2.87-2.88A9.63 9.63 0 0 0 12 2a10 10 0 0 0-8.96 5.52l3.35 2.61C7.18 7.76 9.39 5.99 12 5.99Z"
        fill="#ea4335"
      />
    </svg>
  );
}

function AuthMessage({ message }: { readonly message: AuthMessage | null }) {
  return (
    <div className="auth-message" aria-live="polite">
      {message ? (
        <p
          className={`auth-message-${message.tone}`}
          role={message.tone === "error" ? "alert" : "status"}
        >
          {message.text}
        </p>
      ) : null}
    </div>
  );
}
