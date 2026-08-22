# ReplyGauge portfolio evidence pack

This directory is the shortest path through ReplyGauge for a hiring manager or technical reviewer.
Every artifact uses the checked-in synthetic dataset and can be regenerated without a private account,
paid model, or cloud service.

> **Evidence boundary:** these files demonstrate product behavior and engineering controls. They are
> not customer results, deployed-production proof, or a promise of real-world deflection.

## Review in ten minutes

1. Watch the [captioned 90-second product tour](assets/replygauge-product-tour.webm).
2. Read the [architecture and trust-boundary diagram](architecture.md).
3. Scan the [public regression summary](public-regression-summary.md).
4. Inspect the [activity trace](assets/activity-trace.png) and
   [worker-termination fallback](assets/worker-termination.png).
5. Open the [sample implementation brief](sample-implementation-brief.md).
6. Run the anonymous sample at <http://localhost:3000/sample?autostart=1> after following the
   [local setup](../../README.md#start-locally).

The longer engineering narrative is the [ReplyGauge case study](../case-study.md).

## Artifact register

| Artifact             | What it proves                                                                                                   | What it does not prove                                  |
| -------------------- | ---------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Product tour         | A first-time reviewer can follow discovery → rejection → bounded pilot → trace → failure fallback                | Deployed latency, audio narration, or customer adoption |
| Architecture diagram | Components, data movement, and raw/redacted/provider/telemetry trust boundaries are explicit                     | A cloud environment exists                              |
| Sample brief         | The implementation export is deterministic, aggregate-only, and decision-oriented                                | A workflow is ready to activate                         |
| Trace screenshot     | The happy path exposes activity order, attempts, schema summaries, timing, version, and cost without ticket text | A production trace backend is connected                 |
| Failure screenshot   | Worker termination produces a visible, bounded synthetic failure outcome                                         | A real provider or worker was disrupted                 |
| Regression summary   | Exact synthetic baselines, candidate results, statuses, sample sizes, and identifiers are reviewable             | Production accuracy, ROI, or actual deflection          |
| `manifest.json`      | Each committed evidence file has a reproducible SHA-256 and byte size                                            | Authenticity outside the signed Git history             |

## Reproduce the text evidence

With the locked Node and Python dependencies installed:

```bash
pnpm run evidence:generate
git diff --exit-code -- docs/evidence/sample-implementation-brief.md \
  docs/evidence/public-regression-summary.md docs/evidence/manifest.json
```

The generator runs the same deterministic sample runner used by the product. It writes no ticket
examples: the brief and summary contain aggregate results and version identifiers only. Those two
generated Markdown files are intentionally excluded from Prettier so their committed bytes remain
identical to the generator output; the evidence tests enforce that stronger contract directly.

## Reproduce the screenshots and video

Start ReplyGauge with the instructions in the root README, then run:

```bash
pnpm run evidence:capture
pnpm run evidence:manifest
```

The capture uses the pinned Playwright version at a 1440 × 900 viewport. It opens only the anonymous
synthetic sample, records an approximately 90-second silent tour with on-screen captions, runs the
safe worker-termination simulation, and writes two focused screenshots. Use
`pnpm --filter @resolvelab/web capture:evidence -- --screenshots-only` to refresh only the PNGs.

Before committing regenerated assets, open every file and confirm that it shows the named state,
contains the synthetic-data labels, and exposes no local account, hostname other than localhost,
credential, uploaded content, or browser chrome.

## Integrity and privacy checks

[`manifest.json`](manifest.json) records SHA-256 and size for every file in this directory except the
manifest itself. The root documentation tests recompute those values and fail on drift. The same tests
require every roadmap artifact, the anonymous sample path, the contribution guide, and the synthetic
disclosure to remain discoverable.

The video is intentionally silent and captioned so it remains useful without audio. The complete
voice-over and timing script is in [product-video-script.md](product-video-script.md) if narration is
added for a portfolio page later.
