const foundations = [
  ["Evaluate first", "Measure proposed automation on unseen synthetic tickets."],
  ["Keep evidence visible", "Separate measured results, estimates, and heuristics."],
  ["Route uncertainty", "Treat abstention and human review as designed outcomes."],
] as const;

export default function Home() {
  return (
    <main>
      <section className="hero" aria-labelledby="page-title">
        <p className="eyebrow">Engineering foundation · WP-0.1</p>
        <h1 id="page-title">Know what support automation can safely handle.</h1>
        <p className="lede">
          ResolveLab will test automation opportunities against held-out support tickets before
          anyone relies on them. The current build is infrastructure only—no analysis or uploads are
          enabled yet.
        </p>
        <div className="status" role="status">
          <span aria-hidden="true" />
          Bootstrap scaffold ready · local verification pending
        </div>
      </section>

      <section className="foundations" aria-labelledby="foundation-title">
        <div className="section-heading">
          <p className="eyebrow">Product principles</p>
          <h2 id="foundation-title">Trust is part of the evaluation.</h2>
        </div>
        <div className="grid">
          {foundations.map(([title, description], index) => (
            <article key={title}>
              <p className="index">0{index + 1}</p>
              <h3>{title}</h3>
              <p>{description}</p>
            </article>
          ))}
        </div>
      </section>

      <footer>
        <p>Built with synthetic data only.</p>
        <a href="/api/health/live">Service health</a>
      </footer>
    </main>
  );
}
