import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import RootLayout from "../src/app/layout";
import MethodologyPage from "../src/app/methodology/page";
import Home from "../src/app/page";
import SamplePage from "../src/app/sample/page";

function contrastRatio(foreground: string, background: string): number {
  const luminance = (hex: string) => {
    const channels = hex
      .replace("#", "")
      .match(/.{2}/g)!
      .map((channel) => Number.parseInt(channel, 16) / 255)
      .map((channel) =>
        channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
      );

    return channels[0]! * 0.2126 + channels[1]! * 0.7152 + channels[2]! * 0.0722;
  };

  const lighter = Math.max(luminance(foreground), luminance(background));
  const darker = Math.min(luminance(foreground), luminance(background));
  return (lighter + 0.05) / (darker + 0.05);
}

describe("product shell", () => {
  it("provides semantic navigation, a skip link, and labelled page content", () => {
    const html = renderToStaticMarkup(
      <RootLayout>
        <Home />
      </RootLayout>,
    );

    expect(html).toContain('<html lang="en" data-scroll-behavior="smooth">');
    expect(html).toContain('href="#main-content"');
    expect(html).toContain('aria-label="Primary navigation"');
    expect(html).toContain('href="/sign-in"');
    expect(html).toContain('href="/sign-in?mode=sign-up"');
    expect(html).toContain("Sign in");
    expect(html).toContain("Sign up");
    expect(html).not.toContain(">Account<");
    expect(html).toContain('<main id="main-content"');
    expect(html).toContain('aria-labelledby="page-title"');
  });

  it("starts the synthetic sample path in one link activation", () => {
    const html = renderToStaticMarkup(<Home />);
    const sampleLinks = html.match(/href="\/sample\?autostart=1"/g) ?? [];

    expect(sampleLinks.length).toBeGreaterThanOrEqual(2);
    expect(html).toContain("Run built-in sample");
    expect(html).toContain("built-in sample loads automatically");
    expect(html).toContain('href="/workspace/new"');
    expect(html).toContain("Upload a synthetic CSV");
    expect(html).toContain("Projected deflection");
    expect(html).toContain("not a benchmark or production recommendation");
  });

  it("keeps methodology claims and the sample handoff honest", async () => {
    const methodology = renderToStaticMarkup(<MethodologyPage />);
    const sample = renderToStaticMarkup(await SamplePage());

    expect(methodology).toContain("Measured");
    expect(methodology).toContain("Projected");
    expect(methodology).toContain("Heuristic");
    expect(methodology).toContain("require human review");
    expect(sample).toContain("nothing to upload");
    expect(sample).toContain("automatically loads and evaluates");
    expect(sample).not.toContain("WP‑1.2");
    expect(sample).not.toContain("next work packet");
    expect(sample).not.toContain("actual deflection");
  });

  it("meets WCAG AA contrast for core text and action pairs", () => {
    expect(contrastRatio("#17211d", "#f3f3ed")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#506159", "#f3f3ed")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#ffffff", "#0c6347")).toBeGreaterThanOrEqual(4.5);
    expect(contrastRatio("#b95f00", "#f3f3ed")).toBeGreaterThanOrEqual(3);
  });
});
