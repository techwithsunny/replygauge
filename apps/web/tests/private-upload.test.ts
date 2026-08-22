import { describe, expect, it, vi } from "vitest";

import {
  parsePrivateUploadIntent,
  uploadPrivateCsv,
  type PrivateUploadIntent,
} from "../src/lib/private-upload";

const validIntent = {
  contract_version: "1.1.0",
  dataset_id: "30000000-0000-4000-8000-000000000003",
  upload_url: "https://account.eu.r2.cloudflarestorage.com/private/raw/opaque.csv?signature=safe",
  upload_method: "PUT",
  upload_headers: { "Content-Type": "text/csv" },
  expires_at: "2026-08-22T01:00:00Z",
  raw_delete_due_at: "2026-08-23T00:55:00Z",
  limits: { maximum_bytes: 10 * 1024 * 1024 },
} as const;

describe("private upload transport", () => {
  it("accepts only the versioned presigned PUT contract", () => {
    expect(parsePrivateUploadIntent(validIntent)).toMatchObject({
      contract_version: "1.1.0",
      upload_method: "PUT",
      upload_headers: { "Content-Type": "text/csv" },
    });
    expect(parsePrivateUploadIntent({ ...validIntent, upload_method: "POST" })).toBeNull();
    expect(
      parsePrivateUploadIntent({ ...validIntent, form_fields: { policy: "not-supported" } }),
    ).toBeNull();
    expect(
      parsePrivateUploadIntent({
        ...validIntent,
        upload_headers: { "Content-Type": "text/csv", Authorization: "not-allowed" },
      }),
    ).toBeNull();
    expect(
      parsePrivateUploadIntent({
        ...validIntent,
        upload_url: "http://storage.example.test/upload",
      }),
    ).toBeNull();
  });

  it("uploads the CSV bytes directly with the exact signed request", async () => {
    const fetcher = vi.fn().mockResolvedValue(new Response(null, { status: 200 }));
    const intent = parsePrivateUploadIntent(validIntent) as PrivateUploadIntent;
    const file = new Blob(["ticket_id,body\nsynthetic-1,Example"], { type: "text/csv" });

    await expect(uploadPrivateCsv(intent, file, fetcher)).resolves.toMatchObject({ status: 200 });

    expect(fetcher).toHaveBeenCalledWith(
      validIntent.upload_url,
      expect.objectContaining({
        body: file,
        headers: { "Content-Type": "text/csv" },
        method: "PUT",
        redirect: "error",
        referrerPolicy: "no-referrer",
      }),
    );
  });
});
