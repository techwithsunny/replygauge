import Link from "next/link";

export function SiteHeader() {
  return (
    <header className="site-header">
      <div className="shell site-header-inner">
        <Link className="brand" href="/" aria-label="ResolveLab home">
          <span className="brand-mark" aria-hidden="true">
            <span />
            <span />
            <span />
          </span>
          ResolveLab
        </Link>
        <nav className="primary-navigation" aria-label="Primary navigation">
          <Link href="/">Overview</Link>
          <Link href="/methodology">Methodology</Link>
          <Link href="/workspace">Workspace</Link>
          <Link className="nav-action" href="/sample?autostart=1">
            Try sample data
          </Link>
        </nav>
      </div>
    </header>
  );
}
