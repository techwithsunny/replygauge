export const sampleExportKinds = ["brief", "n8n"] as const;

export type SampleExportKind = (typeof sampleExportKinds)[number];

export interface SampleExportArtifact {
  readonly contract_version: "1.0.0";
  readonly export_id: string;
  readonly run_id: string;
  readonly export_type: "markdown_brief" | "n8n_template";
  readonly status: "ready";
  readonly template_version: string;
  readonly filename: string;
  readonly content_type: string;
  readonly checksum: string;
  readonly created_at: string;
  readonly expires_at: string;
  readonly requires_review: true;
  readonly warnings: readonly string[];
  readonly setup_instructions: readonly string[];
  readonly content: string;
}

const artifactKeys = new Set([
  "contract_version",
  "export_id",
  "run_id",
  "export_type",
  "status",
  "template_version",
  "filename",
  "content_type",
  "checksum",
  "created_at",
  "expires_at",
  "requires_review",
  "warnings",
  "setup_instructions",
  "content",
]);

export function isSampleExportKind(value: string): value is SampleExportKind {
  return sampleExportKinds.some((kind) => kind === value);
}

export function isSampleExportArtifact(value: unknown): value is SampleExportArtifact {
  if (!isRecord(value) || Object.keys(value).some((key) => !artifactKeys.has(key))) return false;
  const validType = value.export_type === "markdown_brief" || value.export_type === "n8n_template";
  const expectedContentType =
    value.export_type === "markdown_brief"
      ? "text/markdown; charset=utf-8"
      : "application/json; charset=utf-8";
  return (
    value.contract_version === "1.0.0" &&
    typeof value.export_id === "string" &&
    typeof value.run_id === "string" &&
    validType &&
    value.status === "ready" &&
    typeof value.template_version === "string" &&
    typeof value.filename === "string" &&
    value.filename.length > 0 &&
    value.content_type === expectedContentType &&
    typeof value.checksum === "string" &&
    /^sha256:[a-f0-9]{64}$/.test(value.checksum) &&
    isIsoTimestamp(value.created_at) &&
    isIsoTimestamp(value.expires_at) &&
    Date.parse(value.expires_at) > Date.parse(value.created_at) &&
    value.requires_review === true &&
    isNonEmptyStringArray(value.warnings) &&
    isNonEmptyStringArray(value.setup_instructions) &&
    typeof value.content === "string" &&
    value.content.length > 0
  );
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isIsoTimestamp(value: unknown): value is string {
  return typeof value === "string" && value.endsWith("Z") && Number.isFinite(Date.parse(value));
}

function isNonEmptyStringArray(value: unknown): value is readonly string[] {
  return (
    Array.isArray(value) &&
    value.length > 0 &&
    value.every((item) => typeof item === "string" && item.length > 0)
  );
}
