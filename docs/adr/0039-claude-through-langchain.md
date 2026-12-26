# ADR-0039: Claude through LangChain as the first real model adapter

- Status: Accepted
- Date: 2026-12-25
- Scope: WP-4.1 model gateway and WP-4.3 draft decisions
- Supersedes: item 5 of [ADR-0003](0003-model-provider-and-gateway.md) and item 8 of
  [ADR-0038](0038-langgraph-draft-workflow.md)
- Superseded in part by: [ADR-0040](0040-consent-before-claude.md), which replaces item 3, the last
  sentence of item 7, and "Before production"

## Context

The gateway had one provider, a deterministic stand-in that always abstains, so the draft workflow had
never been connected to a model that can write. ADR-0003 named OpenAI as the first adapter, but no code
was written for it. The owner asked for a LangChain integration and a real model that can be switched
on for local work.

A paid model also exposed three gaps. A failed call gave its whole reservation back, so money already
spent vanished from the budget. The reservation covered one attempt although the gateway may make two.
Per-ticket cost left out the first attempt of the wider search.

## Decision

1. `model_gateway/claude_provider.py` calls Claude Opus 5.6 with LangChain's `ChatAnthropic`. It is
   the only file that imports LangChain model or Anthropic types. Embeddings stay local.
2. The deterministic provider stays the default. `RESOLVELAB_MODEL_PROVIDER=anthropic` and
   `RESOLVELAB_ANTHROPIC_API_KEY` switch Claude on, and the API won't start with Claude and no key.
   The key has its own name so an `ANTHROPIC_API_KEY` set for another tool is never picked up.
3. Any environment other than `development` or `test` refuses to start with Claude selected. The
   privacy page promises that no model provider receives uploads.
4. The gateway keeps control. LangChain's own retries and cache are off, the host is fixed to
   `api.anthropic.com`, redirects aren't followed, and no tools are offered. LangSmith tracing is
   forced off inside the adapter because the gateway calls it on a separate thread. The SDK's debug
   log, which prints whole requests, is off too. Provider errors are replaced, since they can quote
   the prompt.
5. A refusal ends the request. There is no fallback model, so the recorded model is always the one that
   answered and the price is known in advance.
6. A reservation covers both attempts and counts each prompt byte as a token, which overestimates on
   purpose. When a call fails, the tokens it reported stay charged. If no usage came back, the most
   that attempt could cost is charged. Only a request Anthropic rejected outright costs nothing.
7. A decision lists the successful model calls of earlier attempts, and held-out evaluation adds them
   up. A call that failed is in the budget ledger but not in the per-ticket figures.
8. The evidence prompt moves to 1.1.0 with explicit decision and citation rules, and a 4,000-token limit
   because thinking counts as output.
9. Decision policy 1.1.0 is stricter now that a model can write. Every number and every word outside
   the English alphabet has to appear in the evidence, or the draft is unsupported. A generator that
   asks for a person without writing a draft gets one.

## Cost

[Anthropic's price list](https://platform.claude.com/docs/en/about-claude/pricing), read on
2026-12-25, gives $4 per million input tokens and $20 per million output tokens. A draft with eight
short evidence items is about 3,000 tokens in and up to 1,000 out, or roughly $0.03. That is an
estimate; no paid call has been made. The hard limits are $0.50 per draft call, $1 per run, and $5 per
workspace per day.

## Consequences

Someone who runs the project locally with a key can see real drafts pass through the same
citation, risk, and review checks. A prompt over about 40 KB is refused by the $0.50 limit before it is
sent. A timeout may be charged for more than it cost, which is the safe direction for a limit.

The checks are tested against a fake Anthropic server. Draft quality with the real model is unmeasured.

Approving a dataset covers local processing. It doesn't tell the person that the text will go to
Anthropic, so use invented data only while Claude is on.

## Before production

The app needs its own approval step for sending a dataset to a provider. Deleting a dataset has to
clear the drafts kept in `model_calls`, which it doesn't do today. Failed calls have to count in the
per-ticket figures. The owner has to approve the provider, region, terms, retention, purpose, and cost, and the privacy and
methodology pages have to say so first. Claude Opus 5.6 requires 30-day retention at Anthropic. After
that, item 3 can change.

## Alternatives considered

- **Anthropic's SDK without LangChain:** one dependency fewer, and the gateway uses little of what
  LangChain adds. LangChain was chosen because the owner asked for it and the workflow already ships
  `langchain-core`.
- **LangChain structured output:** the gateway already validates, repairs, and retries against the same
  schema for every provider.
- **Claude Haiku 5.5:** far cheaper at $0.10 and $0.50 per million tokens. Worth comparing once there
  are measured drafts.

## Specification alignment

This keeps the provider boundary, limits, and accounting in
[section 14](../spec.md#14-model-gateway-contract) and prompt immutability in
[section 15](../spec.md#15-prompt-and-version-management).

## Revisit trigger

Revisit before any production use, when the price list changes, or when a second provider is added.
