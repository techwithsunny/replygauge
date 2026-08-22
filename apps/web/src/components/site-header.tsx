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
          <Link href="/">Overview</Link>
          <Link href="/methodology">Methodology</Link>
          <Link href="/workspace">Workspace</Link>
          <Link
            aria-label="Run the built-in synthetic sample"
            className="nav-action"
            href="/sample?autostart=1"
          >
            Built-in sample
          </Link>
        </nav>
      </div>
    </header>
  );
}
