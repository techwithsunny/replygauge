import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { UploadWizard } from "../src/components/upload-wizard";

describe("upload wizard", () => {
  it("states the synthetic-only boundary and accepted limits before file selection", () => {
    const html = renderToStaticMarkup(<UploadWizard />);

    expect(html).toContain("Use synthetic CSV data only.");
    expect(html).toContain("UTF‑8 CSV, 10 MB maximum");
    expect(html).toContain("100–5,000 rows");
    expect(html).toContain("real customer tickets remain prohibited");
    expect(html).toContain('accept=".csv,text/csv"');
    expect(html).toContain("deletion enforcement follows in WP‑2.5");
  });
});
