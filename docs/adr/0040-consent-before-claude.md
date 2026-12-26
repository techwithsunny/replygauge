# ADR-0040: Consent, deletion, and a site limit before Claude can run in production

- Status: Accepted
- Date: 2026-12-25
- Scope: WP-4.1 model gateway, WP-4.3 draft decisions, WP-7.3 public policies, and WP-7.4 deployment
- Supersedes: item 3, the last sentence of item 7, and "Before production" in
  [ADR-0039](0039-claude-through-langchain.md)

## Context

ADR-0039 kept Claude on the developer's own machine and listed what had to change first. Approving the
redacted preview never told anyone that text would go to Anthropic. Deleting a dataset left its drafts in
`model_calls`. A call that failed was paid for but missing from the ticket's cost. Sign-up is open, so
limits per workspace alone don't stop many new accounts from spending together.

## Decision

1. **Consent is per dataset and separate from the redaction approval.** The API holds the wording and the
   web app shows it above an empty tick box. The wording covers everything the prompt holds: the redacted
   ticket, up to 20 evidence items from other tickets, knowledge references, and internal IDs. No existing
   dataset has consent.
2. **The gateway enforces it.** Any provider not marked `local` needs a yes for the request's dataset. The
   gateway asks the database at the start of a call and again right before each send, so a withdrawal
   stops the retry and the wider second search. Without consent the draft generator uses the
   deterministic provider, which sends nothing.
3. **Consent goes out of date.** Its version contains a hash of the wording, so any edit asks everyone
   again. Approving the dataset again also ends it, because the redacted text may be different. A yes names
   the approval it was given for, so a form left open can't agree to a newer one. A draft carries the approval
   its text was read under, and consent to a later one doesn't cover it. The workspace page lists
   every dataset with a yes, so its owner can come back and withdraw.
4. **The record can't be rewritten.** Each yes and each withdrawal adds an audit event with the actor, time,
   provider, and wording version. A trigger refuses updates to `audit_events` and deletion of rows younger
   than 365 days. The retention sweeper removes older ones. Deleting an account still removes its rows.
5. **Deleting a dataset clears its answers.** A trigger on `datasets` empties `model_calls.result_json`
   for both user deletion and the seven-day expiry. An answer that arrives after the deletion is stored
   without its text. A category analysis that finishes after the deletion isn't stored at all. Costs and
   token counts stay. LangGraph runs without a checkpointer and Temporal holds
   identifiers only, so neither keeps drafts or prompts.
6. **Failed calls count.** A reservation now names its ticket. Held-out evaluation adds every paid call for
   the ticket, including failed and rejected ones, and scores only decisions made with the workflow being evaluated.
7. **One limit covers the whole site.** `model_spend_days` has one row per UTC day. A reservation adds its
   largest possible cost to that row in the same transaction, and is refused if the total would pass
   `RESOLVELAB_MODEL_SITE_DAILY_LIMIT_USD`. The row lock makes parallel calls take turns. The real cost
   replaces the reservation afterwards. If a process dies mid-call, its reservation stays counted.
8. **Production can select Claude, but only on purpose.** The default provider is still deterministic.
   Outside `development` and `test`, `RESOLVELAB_MODEL_PROVIDER=anthropic` needs both the key and the site
   limit or the API won't start.

## What Anthropic says

Read on 2026-12-25; the links are under References.

- Claude Opus 5.6 is a "covered model". Anthropic keeps inputs and outputs for at least 30 days, then
  deletes them unless they are flagged or the law requires more. Zero data retention generally isn't
  offered for it.
- Content flagged under the usage policy can be kept for up to 2 years, and safety scores for up to 7.
- The commercial terms say Anthropic may not train models on customer content.
- Its suppliers include cloud hosting worldwide, so consented text leaves the EU boundary of
  [ADR-0004](0004-data-location-and-retention.md).

## Consequences

The privacy, methodology, and security pages are written to be true with Claude on or off. A deployment
without the new variables behaves as before.

At the default $1 a day the site can make about 25 to 30 drafts, going by ADR-0039's $0.03 estimate. A
reservation is several times that, so a few open calls can fill the limit for a moment and a draft may be
refused although the money isn't spent yet. Anyone with an account can use up the day's limit for everyone.
That stops drafts, not the rest of the app.

Withdrawing or deleting can't recall text Anthropic already has. A request that has already started when
someone withdraws still completes. The check happens just before the send, not in the same instant.

The daily limit counts a call on the day it was reserved. A call reserved just before midnight UTC can be
billed just after it, so the bill for one calendar day can pass the limit by the calls open at that moment.
A call that times out is counted at its highest possible cost, because its real cost never comes back.

No paid call has been made. The tests use a fake Anthropic server, and real draft quality is unmeasured.

Known gaps stay open:

- Finding categories again reassigns the test tickets, so evaluating an older workflow afterwards uses the
  newer split.
- If object storage is down before the raw file was ever deleted, the redacted copy waits for storage to
  come back. Claude stops at once either way.
- The run ID on a draft isn't an `evaluation_runs` ID.
- A call that timed out may still be finishing at Anthropic while its retry starts. Both are charged against
  the limits.

## Alternatives considered

- **One consent for the whole workspace:** simpler, but datasets differ in what they contain and who may
  agree to share them.
- **Extending the redaction approval with another tick:** old approvals would then look like consent, and
  withdrawing would undo the redaction approval too.
- **Checking consent in the web app or the API route only:** a call made later in the same run would
  escape it.
- **Adding up the day's reservations under a global lock:** no new table, but deleting an account would
  remove its rows and lower the day's total.
- **Relying on Anthropic's own spending limit:** worth setting as well, but it is monthly, sits outside this
  repository, and can't be tested here.

## Specification alignment

This keeps the gateway duties in [section 14](../spec.md#14-model-gateway-contract) and adds the consent,
deletion, and spending rules a real provider needs.

## Revisit trigger

Revisit when the model, provider, prompt contents, or Anthropic's retention terms change, when the site
limit is reached by ordinary use, or before real customer tickets are allowed.

## References

- [Anthropic: covered models](https://support.claude.com/en/articles/15425695-covered-models)
- [Anthropic: data retention for covered models](https://support.claude.com/en/articles/15425996-data-retention-practices-for-covered-models)
- [Anthropic: how long organization data is stored](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data)
- [Anthropic commercial terms](https://www.anthropic.com/legal/commercial-terms)
- [Anthropic data processing addendum](https://www.anthropic.com/legal/data-processing-addendum)
- [Anthropic subprocessors](https://www.anthropic.com/subprocessors)
- [ADR-0024](0024-budget-reservations-and-sample-admission.md)
