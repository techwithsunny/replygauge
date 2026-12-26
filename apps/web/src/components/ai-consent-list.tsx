"use client";

import { useEffect, useState } from "react";

import { requestConsent } from "./ai-consent";

interface ConsentedDataset {
  readonly agreed_at: string;
  readonly dataset_id: string;
  readonly name: string;
  readonly uploaded_at: string;
}

/** Lets someone come back later and withdraw. Shows nothing until they have agreed to something. */
export function AiConsentList() {
  const [datasets, setDatasets] = useState<readonly ConsentedDataset[]>([]);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let current = true;
    loadConsented().then(
      (loaded) => current && setDatasets(loaded),
      () => current && setFailed(true),
    );
    return () => {
      current = false;
    };
  }, []);

  async function withdraw(datasetId: string) {
    setError("");
    setBusy(datasetId);
    try {
      await requestConsent(`/api/private/datasets/${datasetId}/ai-consent`, { method: "DELETE" });
      setDatasets((shown) => shown.filter((item) => item.dataset_id !== datasetId));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Your choice could not be saved.");
    } finally {
      setBusy("");
    }
  }

  if (failed) {
    return (
      <p className="ai-consent-error" role="alert">
        We couldn&apos;t check which datasets you agreed to share with Anthropic. Reload the page to
        try again.
      </p>
    );
  }
  if (datasets.length === 0) return null;
  return (
    <section className="ai-consent-list" aria-labelledby="ai-consent-list-title">
      <h2 id="ai-consent-list-title">Datasets you agreed to share with Anthropic</h2>
      <p>
        You agreed that redacted text from these datasets can go to Anthropic. Withdrawing stops new
        requests. A request that has already started may still finish, and text already sent
        can&apos;t be taken back.
      </p>
      {error ? (
        <p className="ai-consent-error" role="alert">
          {error}
        </p>
      ) : null}
      <ul>
        {datasets.map((dataset) => (
          <li key={dataset.dataset_id}>
            <div>
              <h3>{dataset.name}</h3>
              <p id={`consented-${dataset.dataset_id}`}>
                Uploaded {utcMinute(dataset.uploaded_at)}. Agreed {utcMinute(dataset.agreed_at)}.
              </p>
            </div>
            <button
              aria-describedby={`consented-${dataset.dataset_id}`}
              className="button button-secondary"
              disabled={busy !== ""}
              onClick={() => void withdraw(dataset.dataset_id)}
              type="button"
            >
              {busy === dataset.dataset_id ? "Withdrawing…" : "Withdraw"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}

function utcMinute(timestamp: string): string {
  return `${new Date(timestamp).toISOString().slice(0, 16).replace("T", " at ")} UTC`;
}

async function loadConsented(): Promise<readonly ConsentedDataset[]> {
  const response = await fetch("/api/private/ai-consents");
  if (!response.ok) throw new Error("Consents are unavailable");
  return (await response.json()) as readonly ConsentedDataset[];
}
