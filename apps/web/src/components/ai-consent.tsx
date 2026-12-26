"use client";

import { useEffect, useId, useState } from "react";

export interface AiConsentReport {
  readonly approved_at: string | null;
  readonly available: boolean;
  readonly granted: boolean;
  readonly granted_at: string | null;
  readonly label: string;
  readonly statements: readonly string[];
  readonly wording_version: string;
}

export function AiConsent({
  datasetId,
  onGranted,
}: {
  readonly datasetId: string;
  readonly onGranted: () => void;
}) {
  const [consent, setConsent] = useState<AiConsentReport | null>(null);
  const [error, setError] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const url = `/api/private/datasets/${datasetId}/ai-consent`;

  useEffect(() => {
    let current = true;
    requestConsent(url).then(
      (loaded) => current && setConsent(loaded),
      (reason: unknown) => current && setError(messageOf(reason)),
    );
    return () => {
      current = false;
    };
  }, [url]);

  async function save(init: RequestInit) {
    setError("");
    setIsSaving(true);
    try {
      const saved = await requestConsent(url, init);
      setConsent(saved);
      if (saved.granted) onGranted();
    } catch (reason) {
      setError(messageOf(reason));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <AiConsentPanel
      consent={consent}
      error={error}
      isSaving={isSaving}
      onAgree={(shown) =>
        void save({
          body: JSON.stringify({
            agree: true,
            approved_at: shown.approved_at,
            wording_version: shown.wording_version,
          }),
          headers: { "content-type": "application/json" },
          method: "POST",
        })
      }
      onWithdraw={() => void save({ method: "DELETE" })}
    />
  );
}

export function AiConsentPanel({
  consent,
  error,
  isSaving,
  onAgree,
  onWithdraw,
}: {
  readonly consent: AiConsentReport | null;
  readonly error: string;
  readonly isSaving: boolean;
  readonly onAgree: (shown: AiConsentReport) => void;
  readonly onWithdraw: () => void;
}) {
  // Always starts unticked. Only the person reading it can change that.
  const [ticked, setTicked] = useState(false);
  const id = useId();
  const message = error ? (
    <p className="ai-consent-error" role="alert">
      {error}
    </p>
  ) : null;

  if (!consent) return message ? <div className="ai-consent">{message}</div> : null;
  // Withdrawing stays possible even if Claude has been switched off since.
  if (!consent.available && !consent.granted) return null;

  if (consent.granted) {
    return (
      <section className="ai-consent" aria-labelledby={`${id}-title`}>
        <h4 id={`${id}-title`}>You agreed to send redacted text to Anthropic</h4>
        <p>
          {consent.granted_at ? `Agreed on ${consent.granted_at.slice(0, 10)}. ` : ""}
          Withdrawing stops new requests for this dataset. A request that has already started may
          still finish, and text already sent can&apos;t be taken back.
        </p>
        {message}
        <button
          className="button button-secondary"
          disabled={isSaving}
          onClick={() => {
            setTicked(false);
            onWithdraw();
          }}
          type="button"
        >
          {isSaving ? "Withdrawing…" : "Withdraw"}
        </button>
      </section>
    );
  }

  return (
    <section className="ai-consent" aria-labelledby={`${id}-title`}>
      <h4 id={`${id}-title`}>Let Claude write drafts for this dataset?</h4>
      <ul id={`${id}-details`}>
        {consent.statements.map((statement) => (
          <li key={statement}>{statement}</li>
        ))}
      </ul>
      <label>
        <input
          aria-describedby={`${id}-details`}
          checked={ticked}
          onChange={(event) => setTicked(event.target.checked)}
          type="checkbox"
        />
        {consent.label}
      </label>
      <p>
        More in the <a href="/privacy#providers">privacy policy</a>.
      </p>
      {message}
      <button
        className="button button-secondary"
        disabled={!ticked || isSaving}
        onClick={() => onAgree(consent)}
        type="button"
      >
        {isSaving ? "Saving…" : "Save my choice"}
      </button>
    </section>
  );
}

export async function requestConsent(url: string, init?: RequestInit): Promise<AiConsentReport> {
  const response = await fetch(url, init);
  const payload: unknown = await response.json();
  if (!response.ok) {
    throw new Error(
      typeof payload === "object" && payload !== null && "detail" in payload
        ? String(payload.detail)
        : "Your choice could not be saved.",
    );
  }
  return payload as AiConsentReport;
}

function messageOf(reason: unknown): string {
  return reason instanceof Error ? reason.message : "Your choice could not be saved.";
}
