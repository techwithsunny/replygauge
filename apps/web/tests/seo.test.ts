import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { metadata as rootMetadata } from "../src/app/layout";
import manifest from "../src/app/manifest";
import { metadata as homeMetadata } from "../src/app/page";
import robots from "../src/app/robots";
import sitemap from "../src/app/sitemap";
import { metadata as signInMetadata } from "../src/app/sign-in/page";

function pngDimensions(relativePath: string): readonly [number, number] {
  const contents = readFileSync(new URL(relativePath, import.meta.url));
  const signature = contents.subarray(0, 8).toString("hex");
  expect(signature).toBe("89504e470d0a1a0a");
  return [contents.readUInt32BE(16), contents.readUInt32BE(20)];
}

describe("search and link-preview metadata", () => {
  it("publishes canonical brand, social-preview, and manifest metadata", () => {
    expect(rootMetadata.metadataBase?.toString()).toBe("https://replygauge.app/");
    expect(rootMetadata.applicationName).toBe("ReplyGauge");
    expect(rootMetadata.manifest).toBe("/manifest.webmanifest");

    const openGraph = rootMetadata.openGraph;
    expect(openGraph).toMatchObject({
      description: expect.stringContaining("held-out synthetic tickets"),
      siteName: "ReplyGauge",
      title: "ReplyGauge",
      type: "website",
      url: "/",
    });
    expect(openGraph && "images" in openGraph ? openGraph.images : undefined).toEqual([
      expect.objectContaining({
        height: 630,
        url: "/brand/replygauge-social-card.png",
        width: 1200,
      }),
    ]);
    expect(rootMetadata.twitter).toMatchObject({
      card: "summary_large_image",
      images: ["/brand/replygauge-social-card.png"],
    });
    expect(homeMetadata.alternates).toEqual({ canonical: "/" });
  });

  it("keeps private account routes out of search results", () => {
    expect(signInMetadata.robots).toMatchObject({ follow: false, index: false });
    expect(robots()).toEqual({
      rules: {
        allow: "/",
        disallow: ["/sign-in", "/workspace"],
        userAgent: "*",
      },
      sitemap: "https://replygauge.app/sitemap.xml",
    });
  });

  it("lists public routes and provides installable brand assets", () => {
    expect(sitemap().map(({ url }) => url)).toEqual([
      "https://replygauge.app/",
      "https://replygauge.app/sample",
      "https://replygauge.app/methodology",
      "https://replygauge.app/privacy",
      "https://replygauge.app/security",
      "https://replygauge.app/acceptable-use",
      "https://replygauge.app/status",
    ]);

    expect(manifest()).toMatchObject({
      background_color: "#f3f3ed",
      display: "standalone",
      name: "ReplyGauge",
      short_name: "ReplyGauge",
      start_url: "/",
      theme_color: "#0c6347",
    });
    expect(pngDimensions("../src/app/apple-icon.png")).toEqual([180, 180]);
    expect(pngDimensions("../public/brand/replygauge-icon-192.png")).toEqual([192, 192]);
    expect(pngDimensions("../public/brand/replygauge-icon-512.png")).toEqual([512, 512]);
    expect(pngDimensions("../public/brand/replygauge-social-card.png")).toEqual([1200, 630]);
  });
});
