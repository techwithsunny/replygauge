import type { Metadata } from "next";
import type { ReactNode } from "react";

import { SiteFooter } from "../components/site-footer";
import { SiteHeader } from "../components/site-header";

import "./styles.css";

export const metadata: Metadata = {
  description:
    "Evaluate support automation with held-out synthetic tickets, explicit guardrails, and visible human review.",
  title: {
    default: "ResolveLab",
    template: "%s · ResolveLab",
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
      </body>
    </html>
  );
}
