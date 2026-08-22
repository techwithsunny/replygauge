"use client";

import { useState } from "react";
import type { UsefulnessRating } from "@resolvelab/contracts";

import { allowsAnonymousUsage, openCookieSettings } from "../lib/cookie-consent";
import { trackLaunchEvent } from "../lib/launch-events";

const choices: readonly { readonly label: string; readonly value: UsefulnessRating }[] = [
  { label: "Yes", value: "yes" },
  { label: "Partly", value: "partly" },
  { label: "Not yet", value: "not_yet" },
];

type RatingState = "consent-required" | "idle" | "sending" | "recorded" | "failed";

export function UsefulnessRatingPanel() {
  const [state, setState] = useState<RatingState>("idle");
  const [selected, setSelected] = useState<UsefulnessRating | null>(null);

  async function rate(value: UsefulnessRating): Promise<void> {
    if (state === "sending" || state === "recorded") return;
    if (!allowsAnonymousUsage()) {
      setState("consent-required");
      openCookieSettings();
      return;
    }
    setSelected(value);
    setState("sending");
    const recorded = await trackLaunchEvent("usefulness_rated", value);
    setState(recorded ? "recorded" : "failed");
  }

  return (
    <section className="usefulness-panel" aria-labelledby="usefulness-title">
      <div>
        <span className="data-label">One-question feedback</span>
        <h2 id="usefulness-title">Did this report change what you would automate?</h2>
        <p>No comment box, account identifier, or report content is collected.</p>
      </div>
      <fieldset disabled={state === "sending" || state === "recorded"}>
        <legend>Choose one response</legend>
        <div className="usefulness-options">
          {choices.map((choice) => (
            <button
              aria-pressed={selected === choice.value}
              className={selected === choice.value ? "is-selected" : undefined}
              key={choice.value}
              onClick={() => void rate(choice.value)}
              type="button"
            >
              {choice.label}
            </button>
          ))}
        </div>
        <p className={`usefulness-status usefulness-status-${state}`} aria-live="polite">
          {state === "sending"
            ? "Recording your rating…"
            : state === "recorded"
              ? "Rating recorded. No ticket content or identity was included."
              : state === "failed"
                ? "The rating was not recorded. Your report is unaffected; choose again to retry."
                : state === "consent-required"
                  ? "Allow anonymous usage in Cookie settings before sending this optional rating."
                  : "Only this response and the event name are counted."}
        </p>
      </fieldset>
    </section>
  );
}
