import Link from "next/link";

import { CookieSettingsButton } from "./cookie-settings-button";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="shell site-footer-inner">
        <div>
          <Link className="footer-brand" href="/">
            ReplyGauge
          </Link>
          <p>Evaluate support automation with evidence before deployment.</p>
        </div>
        <nav className="footer-navigation" aria-label="Footer navigation">
          <Link href="/methodology">Methodology</Link>
          <Link href="/privacy">Privacy</Link>
          <Link href="/security">Security</Link>
          <Link href="/acceptable-use">Acceptable use</Link>
          <CookieSettingsButton />
          <Link href="/status">Service status</Link>
        </nav>
        <div className="footer-signature">
          <p className="footer-attribution">
            <span>A project by</span>{" "}
            <a
              aria-label="techwithsunny on GitHub"
              href="https://github.com/techwithsunny"
              rel="me noreferrer"
              target="_blank"
            >
              techwithsunny
            </a>
            <span aria-hidden="true"> · </span>
            <span>Sunny Talwar</span>
          </p>
          <p className="footer-note">Built with synthetic data only.</p>
        </div>
      </div>
    </footer>
  );
}
