# ReplyGauge product truth

## Purpose

ReplyGauge is a public, portfolio-quality evaluator for support-automation ideas. It helps a support or operations leader understand which repetitive ticket categories may be safe to automate, what must stay in human review, and how an automation proposal performs on held-out synthetic tickets before anyone relies on it.

The initial milestone is a fully local sample-data experience with a deterministic, inspectable report. It does not use paid model calls, real customer tickets, authentication, or uploads.

## Audience and first job

The primary first-time visitor is a support, customer-experience, or operations leader evaluating whether AI automation is worth pursuing. They need to answer three questions quickly:

1. What can this product evaluate?
2. Can I see a credible result without connecting data or a provider?
3. Which outputs are measured, projected, or heuristic?

The primary action is **Run the sample evaluation**. It must be available in one click from the landing page on mobile and desktop.

## Product promises

- Evaluation happens before deployment.
- Held-out tickets are separated from the examples used to propose an automation.
- Evidence, assumptions, exclusions, and review thresholds remain visible.
- Abstention and human review are designed outcomes, not hidden failures.
- Security and refund-related work remains in mandatory human review in the sample experience.
- Sample results and projections are always labelled as synthetic, illustrative, or estimated as appropriate.

## Trust boundaries

- Use synthetic ticket data only until later roadmap packets add private upload handling.
- Do not imply that the sample result is a customer benchmark or production guarantee.
- Do not describe a projection, heuristic, or baseline rule as a measured fact.
- Do not expose ticket text, prompts, credentials, or PII in telemetry.
- Do not suggest that authentication, uploads, model calls, or production deployment exist before their roadmap packets are complete.

## Voice and content

ReplyGauge should sound precise, calm, and candid. Prefer direct descriptions such as “projected deflection” and “mandatory human review” over promotional claims. Explain unfamiliar evaluation terms in the interface. Avoid hype, anthropomorphism, and unsupported commercial claims.

## Established visual direction

The product uses an evidence-led, document-like interface: warm neutral surfaces, dark green ink, restrained green accents, strong typographic hierarchy, hairline separators, and generous whitespace. The results dashboard extends the same evidence-ledger language into dense operational information without introducing floating cards, decorative charts, or a new brand identity.

## Report communication rules

- Lead with the decision and its boundary, then show the supporting metrics and category evidence.
- Every metric keeps its status, sample size, definition version, and formula nearby.
- Missing or unavailable evidence produces a partial state and non-numeric summary; it never silently becomes zero.
- Category volume may influence opportunity order but cannot override mandatory-review policy.
- Traces expose activity names, attempts, durations, statuses, and schemas only—never ticket payloads.
- Tables must become labelled mobile cards rather than requiring horizontal reading at 360 px.

## Confirmed constraints

- Standalone Next.js application; no ChatGPT Sites or managed ChatGPT hosting.
- Accessible landmarks, labels, keyboard operation, visible focus, and sufficient contrast.
- Responsive at mobile and desktop widths.
- No production dependency may be added without owner approval.
- Keep provider-specific SDKs and future orchestration implementation behind internal interfaces.
- Keep `main` runnable and ship roadmap packets as reviewable pull requests.
