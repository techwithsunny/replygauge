export default function SampleLoading() {
  return (
    <main id="main-content" className="sample-state-page sample-loading shell" tabIndex={-1}>
      <span className="data-label">Synthetic data</span>
      <h1>Evaluating the sample fixture.</h1>
      <p role="status" aria-live="polite">
        Validating tickets, assigning the held-out split, and calculating the baseline report.
      </p>
      <div className="loading-track" aria-hidden="true">
        <span />
      </div>
      <ol className="loading-steps">
        <li>Validate fixture</li>
        <li>Score candidate</li>
        <li>Prepare report</li>
      </ol>
    </main>
  );
}
