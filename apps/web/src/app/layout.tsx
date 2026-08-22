import type { Metadata } from "next";
import type { ReactNode } from "react";

import { CookieConsent } from "../components/cookie-consent";
import { SiteFooter } from "../components/site-footer";
import { SiteHeader } from "../components/site-header";

import "./styles.css";

export const metadata: Metadata = {
  authors: [{ name: "Sunny Talwar", url: "https://github.com/techwithsunny" }],
  creator: "Sunny Talwar",
  description:
    "Evaluate support automation with held-out synthetic tickets, explicit guardrails, and visible human review.",
  publisher: "techwithsunny",
  title: {
    default: "ReplyGauge",
    template: "%s · ReplyGauge",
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
