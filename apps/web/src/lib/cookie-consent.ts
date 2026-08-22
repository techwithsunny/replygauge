export const COOKIE_CONSENT_NAME = "replygauge_consent";
export const COOKIE_CONSENT_EVENT = "replygauge:consent-changed";
export const OPEN_COOKIE_SETTINGS_EVENT = "replygauge:open-cookie-settings";

export type CookieConsentChoice = "analytics" | "essential";

export function parseCookieConsent(cookieHeader: string): CookieConsentChoice | null {
  for (const part of cookieHeader.split(";")) {
    const [name, ...valueParts] = part.trim().split("=");
    if (name !== COOKIE_CONSENT_NAME) continue;
    const value = valueParts.join("=");
    return value === "analytics" || value === "essential" ? value : null;
  }
  return null;
}

export function currentCookieConsent(): CookieConsentChoice | null {
  return typeof document === "undefined" ? null : parseCookieConsent(document.cookie);
}

export function subscribeToCookieConsent(onStoreChange: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  window.addEventListener(COOKIE_CONSENT_EVENT, onStoreChange);
  return () => window.removeEventListener(COOKIE_CONSENT_EVENT, onStoreChange);
}

export function allowsAnonymousUsage(cookieHeader?: string): boolean {
  const source = cookieHeader ?? (typeof document === "undefined" ? "" : document.cookie);
  return parseCookieConsent(source) === "analytics";
}

export function persistCookieConsent(choice: CookieConsentChoice): void {
  if (typeof document === "undefined") return;
  const secure = window.location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `${COOKIE_CONSENT_NAME}=${choice}; Max-Age=31536000; Path=/; SameSite=Lax${secure}`;
  window.dispatchEvent(new CustomEvent(COOKIE_CONSENT_EVENT, { detail: choice }));
}

export function openCookieSettings(): void {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new Event(OPEN_COOKIE_SETTINGS_EVENT));
}
