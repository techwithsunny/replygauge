export interface PrivateUploadIntent {
  readonly contract_version: "1.1.0";
  readonly dataset_id: string;
  readonly upload_url: string;
  readonly upload_method: "PUT";
  readonly upload_headers: Readonly<Record<"Content-Type", "text/csv">>;
  readonly expires_at: string;
  readonly raw_delete_due_at: string;
}

type UploadFetch = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;

export function parsePrivateUploadIntent(value: unknown): PrivateUploadIntent | null {
  if (!isRecord(value) || !isExactUploadHeaders(value.upload_headers)) return null;
  if (
    value.contract_version !== "1.1.0" ||
    typeof value.dataset_id !== "string" ||
    !isSafeUploadUrl(value.upload_url) ||
    value.upload_method !== "PUT" ||
    typeof value.expires_at !== "string" ||
    typeof value.raw_delete_due_at !== "string" ||
    "form_fields" in value
  ) {
    return null;
  }
  return value as unknown as PrivateUploadIntent;
}

export async function uploadPrivateCsv(
  intent: PrivateUploadIntent,
  file: Blob,
  fetcher: UploadFetch = fetch,
): Promise<Response> {
  return fetcher(intent.upload_url, {
    body: file,
    cache: "no-store",
    headers: intent.upload_headers,
    method: intent.upload_method,
    redirect: "error",
    referrerPolicy: "no-referrer",
    signal: AbortSignal.timeout(120_000),
  });
}

function isExactUploadHeaders(value: unknown): value is Record<"Content-Type", "text/csv"> {
  if (!isRecord(value)) return false;
  const keys = Object.keys(value);
  return keys.length === 1 && keys[0] === "Content-Type" && value["Content-Type"] === "text/csv";
}

function isSafeUploadUrl(value: unknown): value is string {
  if (typeof value !== "string") return false;
  try {
    const url = new URL(value);
    return (
      url.protocol === "https:" ||
      (url.protocol === "http:" && (url.hostname === "localhost" || url.hostname === "127.0.0.1"))
    );
  } catch {
    return false;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}
