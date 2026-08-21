export function internalHttpEndpoint(value: string | undefined, fallback: string): string {
  const configured = value?.trim();
  if (!configured) return fallback;
  const candidate = configured.includes("://") ? configured : `http://${configured}`;
  const parsed = new URL(candidate);
  if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password) {
    throw new Error("Internal service endpoint must be an HTTP(S) origin without credentials");
  }
  return parsed.origin;
}

export function apiBaseUrl(): string {
  return internalHttpEndpoint(process.env.RESOLVELAB_API_BASE_URL, "http://127.0.0.1:8000");
}
