import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="shell site-header-inner">
        <Link className="brand" href="/" aria-label="ReplyGauge home">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          ReplyGauge
        </Link>
        <nav className="primary-navigation" aria-label="Primary navigation">
          <Link href="/methodology">How it works</Link>
          <Link aria-label="Run the built-in synthetic sample" href="/sample?autostart=1">
            Built-in sample
          </Link>
          <Link href="/workspace/new">Upload CSV</Link>
          <Link className="nav-action" href="/workspace">
            Account
          </Link>
        </nav>
      </div>
    </header>
  );
}
