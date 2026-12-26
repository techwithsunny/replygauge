import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import AcceptableUsePage from "../src/app/acceptable-use/page";
import MethodologyPage from "../src/app/methodology/page";
import PrivacyPage from "../src/app/privacy/page";
import SecurityPage from "../src/app/security/page";
import { SiteFooter } from "../src/components/site-footer";

describe("public release documentation", () => {
  it("publishes exact retention, deletion, and backup boundaries", () => {
    const html = renderToStaticMarkup(<PrivacyPage />);

    expect(html).toContain("hard 24-hour deadline");
    expect(html).toContain("Seven days");
    expect(html).toContain("30 days");
    expect(html).toContain("365 days");
    expect(html).toContain("rolling seven-day window");
    expect(html).toContain("does not claim instant erasure from backups");
    expect(html).toContain("Public-beta access remains synthetic-only");
    expect(html).toContain('href="mailto:privacy@replygauge.app"');
    expect(html).toContain("Hostinger, Cloudflare, Grafana Labs, and Resend");
    expect(html).toContain("stored in the United States regardless of dispatch region");
  });

  it("says what goes to Anthropic, and only with a yes, whether or not Claude is on", () => {
    const html = renderToStaticMarkup(<PrivacyPage />).replaceAll(/\s+/g, " ");

    expect(html).toContain("It starts empty");
    expect(html).toContain("nothing from that dataset goes to Anthropic");
    expect(html).toContain("does not count as agreeing");
    expect(html).toContain("up to 20 pieces of evidence");
    expect(html).toContain("at least 30 days");
    expect(html).toContain("up to 2 years");
    expect(html).toContain("may not train models on what we send");
    expect(html).toContain("out of the EU boundary");
    expect(html).toContain("text already sent can");
    expect(html).toContain("Anthropic is one only for datasets whose owner agreed");
    // The old promise, which stops being true the day Claude is switched on.
    expect(html).not.toContain("No production model provider is enabled");
  });

  it("prohibits unsafe data and unreviewed automation", () => {
    const html = renderToStaticMarkup(<AcceptableUsePage />);

    expect(html).toContain("Passwords, API keys, session tokens");
    expect(html).toContain("Payment-card data");
    expect(html).toContain("Data about children");
    expect(html).toContain("do not have authority and a lawful basis");
    expect(html).toContain("Representing projected deflection as actual operational performance");
    expect(html).toContain("Human control is mandatory");
  });

  it("states implemented security boundaries without certification claims", () => {
    const html = renderToStaticMarkup(<SecurityPage />);

    expect(html).toContain("workspace predicates and PostgreSQL row-level security");
    expect(html).toContain("verified email");
    expect(html).toContain("content-free by construction");
    expect(html).toContain("is not claiming SOC 2");
    expect(html).toContain("private vulnerability-reporting channel remain release gates");
    expect(html).toContain("not proof that a future deployment is secure");
  });

  it("discloses the evaluation formulas, model posture, and limitations", () => {
    const html = renderToStaticMarkup(<MethodologyPage />);

    expect(html).toContain("70/15/15 train, validation, and test split");
    expect(html).toContain("volume (18%)");
    expect(html).toContain("risk penalty has weight 35%");
    expect(html).toContain("Eligible correct-enough held-out tickets ÷ all held-out tickets");
    expect(html).toContain("Projected deflection is not actual deflection");
    expect(html).toContain("deterministic-no-model");
    expect(html).toContain("whose owner ticked the box");
    expect(html).toContain("has not been measured yet");
    expect(html).not.toContain("no production provider");
    expect(html).toContain("Known limitations");
  });

  it("links every release document from the global footer", () => {
    const html = renderToStaticMarkup(<SiteFooter />);

    expect(html).toContain('class="footer-navigation"');
    expect(html).toContain('href="/methodology"');
    expect(html).toContain('href="/privacy"');
    expect(html).toContain('href="/security"');
    expect(html).toContain('href="/acceptable-use"');
    expect(html).toContain('href="/status"');
    expect(html).not.toContain('href="/api/health/live"');
  });

  it("credits the independent portfolio author without obscuring product navigation", () => {
    const html = renderToStaticMarkup(<SiteFooter />);

    expect(html).toContain("A project by");
    expect(html).toContain("Sunny Talwar");
    expect(html).toContain('href="https://github.com/techwithsunny"');
    expect(html).toContain('aria-label="techwithsunny on GitHub"');
    expect(html).toContain('rel="me noreferrer"');
  });
});
