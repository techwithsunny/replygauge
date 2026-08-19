const SAFE_FETCH_SITES = new Set(["none", "same-origin"]);

export function isTrustedMutationRequest(request: Request, configuredOrigin: string | undefined) {
  const expectedOrigin = normaliseOrigin(configuredOrigin);
  if (!expectedOrigin) return false;

  const fetchSite = request.headers.get("sec-fetch-site")?.toLowerCase();
  if (fetchSite && !SAFE_FETCH_SITES.has(fetchSite)) return false;

  const suppliedOrigin = normaliseOrigin(request.headers.get("origin") ?? undefined);
  if (suppliedOrigin) return suppliedOrigin === expectedOrigin;

  // Credentialed browser mutations carry Origin. Origin-less automation is allowed
  // only without cookies and still has to pass bearer-session authentication later.
  return !request.headers.has("cookie") && (!fetchSite || fetchSite === "none");
}

function normaliseOrigin(value: string | undefined): string | null {
  if (!value) return null;
  try {
    return new URL(value).origin;
  } catch {
    return null;
  }
}
