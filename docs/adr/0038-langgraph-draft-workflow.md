# ADR-0038: LangGraph draft workflow with one wider search

- Status: Accepted
- Date: 2026-12-25
- Scope: WP-4.3 draft, abstain, and review decisions

## Context

Drafting a reply takes three steps: retrieve train evidence, generate a draft, and check it against
the policy in [ADR-0020](0020-deterministic-draft-decision-policy.md). The API route ran them in a
straight line with eight evidence items. When the useful ticket ranked ninth, the result was
`insufficient_evidence` even though the answer was in the dataset.

Searching again adds a loop, and the loop needs a rule that stops it and a rule that keeps it from
overriding a request for human review.

## Decision

1. `draft_workflow.py` defines the steps as a LangGraph `StateGraph`: `retrieve`, `draft`, `check`,
   and a conditional edge from `check` that either returns to `retrieve` or ends.
2. The first attempt reads up to 8 evidence items and the second up to 20. There is no third attempt.
3. Only `insufficient_evidence` can start the second attempt, and only when more train evidence
   exists. Mandatory-review risks, unsupported drafts, low scores, and a generator that asks for a
   person all end the run. A draft the generator labels insufficient is still a draft, so it ends the
   run too.
4. Each attempt goes through the same train-only retrieval, model gateway, citation check, and
   decision policy, and reads its evidence back from storage so a withdrawn item can't be cited.
   LangGraph chooses the next step and never decides whether a draft is safe.
5. If the second attempt fails, the first abstention stands and the log records only the error type. If
   the first attempt fails, the request fails.
6. LangSmith tracing is forced off in code around every run. LangGraph installs the LangSmith client,
   which would upload graph inputs and outputs if its environment variables were set.
7. The graph has no checkpointer and refuses one from a parent graph. State lives in memory for one request, so ticket text gains no new
   storage location. Temporal remains the only durable workflow engine
   ([ADR-0022](0022-temporal-workflow-boundary.md)).
8. The LangChain dependency is `langchain-core`, which LangGraph requires. The application uses no
   LangChain model, retriever, or agent classes, because ADR-0003 keeps provider SDK types inside the
   model gateway.

## Consequences

The steps and the stopping rule are visible in one file and tested without a database. A ticket can
use two model requests instead of one, or four provider calls if the gateway has to repair both
responses. All pass through the gateway's budget and privacy checks.

The default provider is still the deterministic fake, which always abstains. With it, a category that
has more than eight evidence items and no mandatory review now runs both attempts and still returns
`insufficient_evidence`.
The wider search changes a result only when a generator that can write drafts is configured.

Held-out evaluation reads cost and latency from the model call behind the final decision. The first
attempt's call is stored and counted against the budget, but it is missing from the per-ticket figures.
Cost is zero today, and the latency comes from the deterministic provider. Both figures must include
every attempt before a paid provider is enabled.

Widening gives a ticket a new decision, and a new decision gives its dataset a new evaluation.
Migration `0020` drops a uniqueness rule that rejected a second evaluation with the same settings.
Repeating a request marks its decision as the latest, and evaluation scores the latest one.

The change adds `langgraph`, `langsmith`, and their dependencies to the API image. All are pinned in
`uv.lock` and covered by the dependency and image scans.

## Alternatives considered

- **Always retrieve 20 items:** simpler, but it sends more ticket text to the provider on every request.
- **A loop written by hand:** workable for one branch, but the stopping rule would sit inside an API
  route next to authentication and error handling.
- **LangGraph checkpoints with a human-review interrupt:** rejected because review decisions are
  already persisted, and checkpoints would store ticket text outside the retention policy.
- **LangChain retrievers and chat models:** rejected because they would bypass the governed gateway and
  the train-only evidence identifiers.

## Specification alignment

This implements FR-018 through FR-023 in
[section 8.3](../spec.md#83-reply-generation-and-evidence) and keeps the provider boundary in
[section 14](../spec.md#14-model-gateway-contract). The API response contract is unchanged.

## Revisit trigger

Revisit before a paid provider is enabled, if a third attempt or another tool is proposed, or if
LangSmith tracing is wanted for synthetic data.

## References

- [LangGraph Graph API](https://docs.langchain.com/oss/python/langgraph/graph-api)
- [LangSmith tracing without environment variables](https://docs.langchain.com/langsmith/trace-without-env-vars)
- [ADR-0019](0019-train-only-evidence-citations.md)
- [WP-4.3](../roadmap.md#wp-43--draft-abstain-and-review-decisions)
