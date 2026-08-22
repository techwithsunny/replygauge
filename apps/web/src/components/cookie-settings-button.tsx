"use client";

import { openCookieSettings } from "../lib/cookie-consent";

export function CookieSettingsButton() {
  return (
    <button className="footer-link-button" onClick={openCookieSettings} type="button">
      Cookie settings
    </button>
  );
}
