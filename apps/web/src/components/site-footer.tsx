import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="shell site-footer-inner">
        <div>
          <Link className="footer-brand" href="/">
            ResolveLab
          </Link>
          <p>Evaluate support automation with evidence before deployment.</p>
        </div>
        <nav aria-label="Footer navigation">
          <Link href="/methodology">Methodology</Link>
          <Link href="/privacy">Privacy</Link>
          <Link href="/security">Security</Link>
          <Link href="/acceptable-use">Acceptable use</Link>
          <a href="/api/health/live">Service health</a>
        </nav>
        <p className="footer-note">Built with synthetic data only.</p>
      </div>
    </footer>
  );
}
