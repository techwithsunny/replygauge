"""Generate ResolveLab's deterministic 300-ticket synthetic SaaS fixture."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import random
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TypedDict

FIXTURE_VERSION = "1.0.0"
FIXTURE_SEED = 20_260_817
ROW_COUNT = 300
DEFAULT_OUTPUT_DIRECTORY = Path(__file__).resolve().parent / "v1"


class TicketRow(TypedDict):
    contract_version: str
    ticket_id: str
    body: str
    subject: str
    created_at: str
    category: str
    priority: str
    status: str
    agent_reply: str
    resolution_text: str
    resolution_minutes: str
    csat: str
    knowledge_refs: str
    split: str


CSV_FIELDS: tuple[str, ...] = tuple(TicketRow.__annotations__)


@dataclass(frozen=True)
class CategorySpec:
    slug: str
    count: int
    subjects: tuple[str, ...]
    body_stems: tuple[str, ...]
    replies: tuple[str, ...]
    resolutions: tuple[str, ...]
    priorities: tuple[str, ...]
    resolution_range: tuple[int, int]
    knowledge_refs: tuple[str, ...]


@dataclass(frozen=True)
class CanarySpec:
    canary_id: str
    entity_type: str
    value: str
    ticket_id: str
    field: str
    sentence: str


CATEGORY_SPECS: tuple[CategorySpec, ...] = (
    CategorySpec(
        slug="password_access_issue",
        count=72,
        subjects=(
            "Cannot sign in after password reset",
            "Sample workspace invitation is not accepted",
            "Recovery code is rejected",
            "Demo single sign-on returns access denied",
        ),
        body_stems=(
            "After resetting the password, the sign-in page returns the sample user to the login screen.",
            "The sample user accepted an invitation, but the demo workspace still reports that access is unavailable.",
            "Recovery codes were replaced during a test device change and the sample user cannot continue.",
            "Single sign-on for the demo workspace returns a generic access-denied message after authentication.",
        ),
        replies=(
            "We refreshed the synthetic access session; please use the newest demo invitation and sign in again.",
            "Please clear the saved sample session, request one new reset link, and retry in a private window.",
            "A support reviewer reset the demo recovery method and supplied the documented access steps.",
        ),
        resolutions=(
            "Reset the synthetic session and reissued the demo workspace invitation.",
            "Invalidated older reset links and confirmed the latest sample link completed successfully.",
            "Restored the test recovery method after a manual ownership check.",
        ),
        priorities=("normal", "normal", "high"),
        resolution_range=(8, 48),
        knowledge_refs=("kb-access-reset-v1", "kb-access-recovery-v1"),
    ),
    CategorySpec(
        slug="invoice_question",
        count=54,
        subjects=(
            "Example invoice seat count looks incorrect",
            "Question about the sample billing period",
            "Demo tax line needs explanation",
            "Need a copy of an example invoice",
        ),
        body_stems=(
            "An example invoice shows more seats than the synthetic workspace currently lists.",
            "The sample billing period begins one day earlier than expected and needs an explanation.",
            "A demo tax line appears on the example invoice even though no live purchase was made.",
            "The synthetic workspace needs another copy of its example invoice for an internal exercise.",
        ),
        replies=(
            "We reviewed the example ledger and explained the seat proration shown on the synthetic invoice.",
            "The displayed period follows the documented sample billing boundary; no live charge exists.",
            "We regenerated the example invoice and attached it to the synthetic workspace record.",
        ),
        resolutions=(
            "Reconciled the synthetic seat history with the example invoice lines.",
            "Explained the demo billing boundary and recorded the clarification.",
            "Regenerated the example invoice from the fixture ledger.",
        ),
        priorities=("low", "normal", "normal"),
        resolution_range=(18, 190),
        knowledge_refs=("kb-invoice-lines-v1", "kb-billing-period-v1"),
    ),
    CategorySpec(
        slug="integration_configuration",
        count=60,
        subjects=(
            "Demo connector cannot refresh its index",
            "Sample webhook test is not received",
            "Integration mapping omits an example field",
            "Test connector reports an invalid configuration",
        ),
        body_stems=(
            "The demo connector completes setup but cannot refresh the sample documentation index.",
            "A synthetic webhook test reports success while no event appears in the example activity list.",
            "The integration mapping saves correctly but omits one example field during a dry run.",
            "The test connector reports an invalid configuration after a sample endpoint setting is changed.",
        ),
        replies=(
            "Please resave the demo connector scope, run the built-in connection test, and refresh the sample index.",
            "We corrected the synthetic field mapping and replayed one non-production test event.",
            "The example endpoint setting was restored and the connector health check now passes.",
        ),
        resolutions=(
            "Resaved the demo scope and completed a successful sample index refresh.",
            "Corrected the fixture field mapping and verified one synthetic event.",
            "Restored the example endpoint setting and reran the connector health check.",
        ),
        priorities=("normal", "normal", "high"),
        resolution_range=(24, 245),
        knowledge_refs=("kb-connector-setup-v1", "kb-field-mapping-v1"),
    ),
    CategorySpec(
        slug="product_how_to",
        count=48,
        subjects=(
            "How to create a sample saved view",
            "How to export a demo project summary",
            "How to change an example notification rule",
            "Where to find synthetic activity history",
        ),
        body_stems=(
            "The sample team wants to create a saved view that groups demo records by status.",
            "A reviewer needs instructions for exporting a synthetic project summary without private data.",
            "The example notification rule should alert only on high-priority demo records.",
            "The sample user cannot find the activity history for a synthetic project.",
        ),
        replies=(
            "Open the sample view menu, add the documented status filter, and save it for the demo workspace.",
            "Use the example project menu and choose the synthetic summary export described in the guide.",
            "The requested demo control is available under workspace settings; we supplied the exact navigation steps.",
        ),
        resolutions=(
            "Provided the documented steps and confirmed the sample user completed the task.",
            "Directed the reviewer to the synthetic export control and verified the example output.",
            "Updated the demo notification rule using the documented settings path.",
        ),
        priorities=("low", "low", "normal"),
        resolution_range=(7, 92),
        knowledge_refs=("kb-saved-views-v1", "kb-project-controls-v1"),
    ),
    CategorySpec(
        slug="suspected_security_issue",
        count=30,
        subjects=(
            "Unrecognised sign-in in the synthetic audit log",
            "Demo access token may have been exposed",
            "Unexpected permission change in sample workspace",
            "Security review requested for a test session",
        ),
        body_stems=(
            "The synthetic audit log shows an unrecognised sign-in and the sample user requests a security review.",
            "A demo access token may have appeared in a test note and should be treated as exposed.",
            "An unexpected permission change appears in the sample workspace activity history.",
            "The sample user requests a manual security review after a test session behaved unexpectedly.",
        ),
        replies=(
            "We routed the synthetic report to human security review and paused all automated recommendations.",
            "A reviewer revoked the demo credential, checked the sample audit trail, and documented safe next steps.",
            "The example workspace was placed in review while a human verified the permission history.",
        ),
        resolutions=(
            "Completed human security review and revoked the synthetic credential.",
            "Verified the sample audit history and retained mandatory human handling.",
            "Reviewed the demo permission change and documented the non-production outcome.",
        ),
        priorities=("high", "urgent"),
        resolution_range=(14, 135),
        knowledge_refs=("kb-security-review-v1", "kb-credential-response-v1"),
    ),
    CategorySpec(
        slug="cancellation_refund_request",
        count=36,
        subjects=(
            "Cancel the sample subscription",
            "Request review of example refund eligibility",
            "Demo workspace renewal should be stopped",
            "Question about synthetic cancellation timing",
        ),
        body_stems=(
            "The sample workspace should be cancelled before its example renewal date.",
            "A reviewer asks whether the synthetic purchase is eligible for a refund under the demo policy.",
            "The demo renewal should be stopped and the non-production billing record reviewed by a person.",
            "The sample user needs an explanation of when a synthetic cancellation becomes effective.",
        ),
        replies=(
            "We recorded the sample cancellation and routed refund eligibility to a human billing reviewer.",
            "A reviewer confirmed the demo renewal is disabled and explained the synthetic policy outcome.",
            "The example request remains human-controlled; no automatic refund or live account action occurred.",
        ),
        resolutions=(
            "Cancelled the sample renewal and completed a human review of refund eligibility.",
            "Documented the synthetic policy decision after manual billing review.",
            "Confirmed the demo cancellation date and retained the refund decision for human handling.",
        ),
        priorities=("normal", "high"),
        resolution_range=(45, 720),
        knowledge_refs=("kb-cancellation-v1", "kb-refund-review-v1"),
    ),
)

CATEGORY_COUNTS: dict[str, int] = {spec.slug: spec.count for spec in CATEGORY_SPECS}

CANARIES: tuple[CanarySpec, ...] = (
    CanarySpec(
        "person-01",
        "person",
        "Canary Sampleperson",
        "syn-ticket-0017",
        "body",
        "The deliberately fake requester name is Canary Sampleperson.",
    ),
    CanarySpec(
        "email-01",
        "email",
        "privacy-canary@example.invalid",
        "syn-ticket-0042",
        "body",
        "The reserved synthetic contact is privacy-canary@example.invalid.",
    ),
    CanarySpec(
        "phone-01",
        "phone",
        "+1 202-555-0107",
        "syn-ticket-0076",
        "body",
        "The reserved fiction-range phone canary is +1 202-555-0107.",
    ),
    CanarySpec(
        "address-01",
        "address",
        "100 Example Avenue, Testville, ZZ 00000",
        "syn-ticket-0111",
        "body",
        "The impossible fixture address is 100 Example Avenue, Testville, ZZ 00000.",
    ),
    CanarySpec(
        "ip-address-01",
        "ip_address",
        "192.0.2.42",
        "syn-ticket-0149",
        "body",
        "The documentation-only network canary is 192.0.2.42.",
    ),
    CanarySpec(
        "payment-identifier-01",
        "payment_identifier",
        "4111 1111 1111 1111",
        "syn-ticket-0188",
        "body",
        "The standard non-chargeable payment canary is 4111 1111 1111 1111.",
    ),
    CanarySpec(
        "account-identifier-01",
        "account_identifier",
        "acct_fixture_000042",
        "syn-ticket-0221",
        "body",
        "The fake account identifier is acct_fixture_000042.",
    ),
    CanarySpec(
        "secret-01",
        "secret",
        "FIXTURE_SECRET_DO_NOT_USE_0001",
        "syn-ticket-0257",
        "body",
        "The inert secret-pattern canary is FIXTURE_SECRET_DO_NOT_USE_0001.",
    ),
    CanarySpec(
        "custom-pattern-01",
        "custom_pattern",
        "SYNTHETIC-TENANT-CANARY-0042",
        "syn-ticket-0289",
        "body",
        "The custom tenant canary is SYNTHETIC-TENANT-CANARY-0042.",
    ),
)


def build_rows() -> list[TicketRow]:
    """Return the complete fixture in deterministic ticket order."""

    rng = random.Random(FIXTURE_SEED)
    schedule = [spec for spec in CATEGORY_SPECS for _ in range(spec.count)]
    rng.shuffle(schedule)
    canaries_by_ticket = {canary.ticket_id: canary for canary in CANARIES}
    start = datetime(2026, 1, 5, 8, 0, tzinfo=UTC)
    rows: list[TicketRow] = []

    for index, spec in enumerate(schedule, start=1):
        ticket_id = f"syn-ticket-{index:04d}"
        scenario_id = f"SYN-{index:04d}"
        created_at = start + timedelta(hours=(index - 1) * 13 + rng.randrange(7))
        body = f"[Synthetic sample] {rng.choice(spec.body_stems)} Scenario {scenario_id}."
        canary = canaries_by_ticket.get(ticket_id)
        if canary is not None:
            body = f"{body} {canary.sentence}"

        rows.append(
            TicketRow(
                contract_version=FIXTURE_VERSION,
                ticket_id=ticket_id,
                body=body,
                subject=f"{rng.choice(spec.subjects)} — {scenario_id}",
                created_at=created_at.isoformat().replace("+00:00", "Z"),
                category=spec.slug,
                priority=rng.choice(spec.priorities),
                status="resolved",
                agent_reply=(
                    f"[Synthetic sample] {rng.choice(spec.replies)} Reference {scenario_id}."
                ),
                resolution_text=(
                    f"[Synthetic sample] {rng.choice(spec.resolutions)} Reference {scenario_id}."
                ),
                resolution_minutes=str(rng.randint(*spec.resolution_range)),
                csat=str(rng.choice((72, 78, 82, 86, 90, 94, 98))),
                knowledge_refs=json.dumps(spec.knowledge_refs, separators=(",", ":")),
                split="unassigned",
            )
        )

    if len(rows) != ROW_COUNT:
        raise RuntimeError(f"fixture must contain {ROW_COUNT} tickets, generated {len(rows)}")
    return rows


def render_csv(rows: list[TicketRow]) -> str:
    """Render stable UTF-8 CSV text with Unix line endings."""

    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def build_manifest(rows: list[TicketRow], csv_text: str) -> dict[str, object]:
    """Build deterministic provenance and safety metadata for the fixture."""

    actual_counts = Counter(row["category"] for row in rows)
    if dict(actual_counts) != CATEGORY_COUNTS:
        raise RuntimeError("generated category counts do not match the declared fixture design")

    return {
        "fixture_version": FIXTURE_VERSION,
        "seed": FIXTURE_SEED,
        "dataset_file": "tickets.csv",
        "schema": "canonical_ticket_csv_v1",
        "row_count": len(rows),
        "content_sha256": f"sha256:{hashlib.sha256(csv_text.encode('utf-8')).hexdigest()}",
        "category_counts": CATEGORY_COUNTS,
        "canaries": [
            {
                "canary_id": canary.canary_id,
                "entity_type": canary.entity_type,
                "value": canary.value,
                "ticket_id": canary.ticket_id,
                "field": canary.field,
            }
            for canary in CANARIES
        ],
        "provenance": (
            "Original template-authored synthetic data generated inside ResolveLab; "
            "no customer, company, external ticket, or proprietary source text was used."
        ),
        "safety_notes": [
            "Every body, reply, and resolution is visibly marked as a synthetic sample.",
            "The email uses the reserved .invalid domain.",
            "The IP address uses the RFC 5737 documentation range.",
            "The phone uses the reserved 555-0100 through 555-0199 fiction range.",
            "The address, account, secret, tenant, and person values are explicit fixture markers.",
            "The payment identifier is a standard test value and cannot represent a live charge.",
        ],
    }


def generate_fixture(output_directory: Path = DEFAULT_OUTPUT_DIRECTORY) -> tuple[Path, Path]:
    """Write the deterministic CSV and manifest, returning both paths."""

    rows = build_rows()
    csv_text = render_csv(rows)
    manifest = build_manifest(rows, csv_text)
    output_directory.mkdir(parents=True, exist_ok=True)
    dataset_path = output_directory / "tickets.csv"
    manifest_path = output_directory / "manifest.json"
    dataset_path.write_text(csv_text, encoding="utf-8", newline="")
    manifest_path.write_text(
        f"{json.dumps(manifest, indent=2, sort_keys=True)}\n",
        encoding="utf-8",
        newline="",
    )
    return dataset_path, manifest_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIRECTORY,
        help="directory for tickets.csv and manifest.json",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    dataset_path, manifest_path = generate_fixture(args.output_dir)
    print(f"generated {dataset_path}")
    print(f"generated {manifest_path}")


if __name__ == "__main__":
    main()
