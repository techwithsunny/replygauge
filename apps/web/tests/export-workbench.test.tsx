import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { ExportWorkbench } from "../src/components/export-workbench";
import { isSampleExportArtifact } from "../src/lib/exports";

const artifact = {
  contract_version: "1.0.0",
  export_id: "82eb622e-276f-4de9-a3ed-456d5719e59e",
  run_id: "0bbf952d-b447-5770-9291-c8c577ce60ae",
  export_type: "markdown_brief",
  status: "ready",
  template_version: "1.0.0",
  filename: "replygauge-implementation-brief.md",
  content_type: "text/markdown; charset=utf-8",
  checksum: "sha256:" + "a".repeat(64),
  created_at: "2026-08-18T12:30:00.000Z",
  expires_at: "2026-08-18T12:45:00.000Z",
  requires_review: true,
  warnings: ["Synthetic evaluation only."],
  setup_instructions: ["Verify identifiers."],
  content: "# ReplyGauge implementation brief",
} as const;

describe("export workbench", () => {
  it("renders review-first choices without an automatic download", () => {
    const html = renderToStaticMarkup(
      <ExportWorkbench runId="0bbf952d-b447-5770-9291-c8c577ce60ae" />,
    );

    expect(html).toContain("Implementation brief");
    expect(html).toContain("n8n pilot template");
    expect(html).toContain("Optional implementation files");
    expect(html).toContain("not files you need to upload");
    expect(html).toContain("Open optional technical exports");
    expect(html).toContain("Markdown brief and inactive n8n JSON");
    expect(html).toContain("Prepare file");
    expect(html).toContain("No source code is exposed here");
    expect(html).toContain("without rendering raw JSON or Markdown");
    expect(html).toContain("Inactive, manual-only, and credential-free");
    expect(html).not.toContain("Artifact preview");
    expect(html).not.toContain("<pre");
  });

  it("accepts only the closed, expiring artifact contract", () => {
    expect(isSampleExportArtifact(artifact)).toBe(true);
    expect(isSampleExportArtifact({ ...artifact, requires_review: false })).toBe(false);
    expect(isSampleExportArtifact({ ...artifact, expires_at: artifact.created_at })).toBe(false);
    expect(isSampleExportArtifact({ ...artifact, raw_ticket_text: "blocked" })).toBe(false);
    expect(
      isSampleExportArtifact({
        ...artifact,
        export_type: "n8n_template",
        content_type: "text/markdown; charset=utf-8",
      }),
    ).toBe(false);
  });
});
