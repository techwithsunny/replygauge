# Accessibility and performance release gate

ResolveLab targets WCAG 2.2 AA and a usable 360 px mobile experience. Automated checks are a release guardrail, not a substitute for assistive-technology and keyboard review.

## Automated coverage

`pnpm test:accessibility` runs Chromium checks at desktop and 360 px mobile widths. It covers the landing page, deterministic sample report, public policy and methodology pages, sign-in, keyboard focus, reduced-motion behavior, horizontal overflow, and 200% text scaling. The authenticated workspace and the upload, privacy-review, and held-out evaluation states are also scanned in their existing end-to-end journeys.

The suite fails on WCAG 2 A/AA, WCAG 2.1 A/AA, or WCAG 2.2 AA findings reported by axe-core. Horizontally scrollable evidence regions must be named and keyboard-focusable, and compact report layouts must provide a non-tabular mobile presentation.

## Performance budgets

`pnpm test:performance` enforces deterministic browser budgets on the two public entry paths:

| Route                      | First-party transfer budget | DOM-node budget |
| -------------------------- | --------------------------: | --------------: |
| Landing page               |             1,500,000 bytes |       350 nodes |
| Completed synthetic sample |             2,500,000 bytes |     1,500 nodes |

The transfer budget covers same-origin resources observed by the browser. The DOM budget prevents an accidentally unbounded report. Held-out case tables render 12 records per page; mobile layouts use labelled cards rather than a horizontally compressed case table.

Wall-clock timing is deliberately excluded from CI because shared runners make it unstable. Deployed staging and production still require Core Web Vitals observation under WP-7.4 operations and the M7 exit gate.

## Manual release review

Before a public release:

1. Complete every public path and the authenticated upload journey using only the keyboard.
2. Confirm focus remains visible and follows reading order.
3. Review the landing, sample, methodology, privacy, sign-in, workspace, and analysis pages at 360 px and 200% browser zoom.
4. Confirm VoiceOver announces headings, navigation landmarks, form labels, status updates, tables, charts, and pagination controls meaningfully.
5. Enable reduced motion and verify the loading state remains understandable without repeating animation.
6. Run a deployed Lighthouse accessibility and performance check and record the environment and date; do not represent local CI budgets as production latency measurements.
