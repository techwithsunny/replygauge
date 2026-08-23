import type { Metadata } from "next";

export const siteUrl = new URL("https://replygauge.app");

export const siteDescription =
  "Evaluate support automation with held-out synthetic tickets, explicit guardrails, and visible human review.";

const socialImage = {
  alt: "ReplyGauge — evaluate support automation before deployment",
  height: 630,
  url: "/brand/replygauge-social-card.png",
  width: 1200,
} as const;

interface PageMetadataOptions {
  readonly absoluteTitle?: boolean;
  readonly description: string;
  readonly path: `/${string}` | "/";
  readonly title: string;
}

export function publicPageMetadata({
  absoluteTitle = false,
  description,
  path,
  title,
}: PageMetadataOptions): Metadata {
  return {
    alternates: { canonical: path },
    description,
    openGraph: {
      description,
      images: [socialImage],
      locale: "en_GB",
      siteName: "ReplyGauge",
      title,
      type: "website",
      url: path,
    },
    title: absoluteTitle ? { absolute: title } : title,
    twitter: {
      card: "summary_large_image",
      description,
      images: [socialImage.url],
      title,
    },
  };
}

export function privatePageMetadata({ description, path, title }: PageMetadataOptions): Metadata {
  return {
    alternates: { canonical: path },
    description,
    robots: {
      follow: false,
      index: false,
    },
    title,
  };
}
