import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { UploadWizard } from "../src/components/upload-wizard";

describe("upload wizard", () => {
  it("states the synthetic-only boundary and accepted limits before file selection", () => {
    const html = renderToStaticMarkup(<UploadWizard />);

    expect(html).toContain("Use a safe synthetic CSV.");
    expect(html).toContain("UTF‑8 CSV, 10 MB maximum");
    expect(html).toContain("100–5,000 rows");
    expect(html).toContain("download the same 300-ticket dataset");
    expect(html).toContain('href="/sample-data/replygauge-synthetic-tickets.csv"');
    expect(html).toContain("Download sample CSV");
    expect(html).toContain('accept=".csv,text/csv"');
    expect(html).toContain("Immediate after redaction; 24-hour hard limit");
  });
});
