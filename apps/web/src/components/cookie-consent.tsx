"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

import {
  currentCookieConsent,
  type CookieConsentChoice,
  OPEN_COOKIE_SETTINGS_EVENT,
  persistCookieConsent,
  subscribeToCookieConsent,
} from "../lib/cookie-consent";

export function CookieConsent() {
  const choice = useSyncExternalStore(subscribeToCookieConsent, currentCookieConsent, () => null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const isOpen = settingsOpen || choice === null;

  useEffect(() => {
    function openSettings(): void {
      setSettingsOpen(true);
    }

    window.addEventListener(OPEN_COOKIE_SETTINGS_EVENT, openSettings);
    return () => {
      window.removeEventListener(OPEN_COOKIE_SETTINGS_EVENT, openSettings);
    };
  }, []);

  function choose(nextChoice: CookieConsentChoice): void {
    persistCookieConsent(nextChoice);
    setSettingsOpen(false);
  }

  if (!isOpen) return null;

  return (
    <section className="cookie-consent" aria-label="Cookie choices" aria-live="polite">
      <div className="cookie-consent-copy">
        <h2>Choose how ReplyGauge uses cookies.</h2>
        <p>
          Essential cookies keep sign-in, security, and your cookie choice working. With permission,
          we also count a small allowlist of anonymous product events—never ticket text, file names,
          prompts, replies, or personal data. Current choice: {choice ?? "not set"}.
        </p>
        <a className="text-link" href="/privacy#cookies">
          Read the cookie details
        </a>
      </div>
      <div className="cookie-consent-actions">
        <button
          className="button button-secondary"
          onClick={() => choose("essential")}
          type="button"
        >
          Essential only
        </button>
        <button className="button button-primary" onClick={() => choose("analytics")} type="button">
          Allow anonymous usage
        </button>
      </div>
    </section>
  );
}
