import type { Metadata } from "next";
import type { ReactNode } from "react";

import { CookieConsent } from "../components/cookie-consent";
import { SiteFooter } from "../components/site-footer";
import { SiteHeader } from "../components/site-header";
import { siteDescription, siteUrl } from "../lib/seo";

import "./styles.css";

export const metadata: Metadata = {
  applicationName: "ReplyGauge",
  authors: [{ name: "Sunny Talwar", url: "https://github.com/techwithsunny" }],
  category: "technology",
  creator: "Sunny Talwar",
  description: siteDescription,
  keywords: [
    "support automation",
    "AI evaluation",
    "held-out evaluation",
    "human review",
    "customer support operations",
  ],
  manifest: "/manifest.webmanifest",
  metadataBase: siteUrl,
  openGraph: {
    description: siteDescription,
    images: [
      {
        alt: "ReplyGauge — evaluate support automation before deployment",
        height: 630,
        url: "/brand/replygauge-social-card.png",
        width: 1200,
      },
    ],
    locale: "en_GB",
    siteName: "ReplyGauge",
    title: "ReplyGauge",
    type: "website",
    url: "/",
  },
  publisher: "techwithsunny",
  title: {
    default: "ReplyGauge",
    template: "%s · ReplyGauge",
  },
  twitter: {
    card: "summary_large_image",
    description: siteDescription,
    images: ["/brand/replygauge-social-card.png"],
    title: "ReplyGauge",
  },
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  return (
    <html lang="en" data-scroll-behavior="smooth">
      <body>
        <a className="skip-link" href="#main-content">
          Skip to main content
        </a>
        <SiteHeader />
        {children}
        <SiteFooter />
        <CookieConsent />
      </body>
    </html>
  );
}
