from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from resolvelab_contracts import CanonicalTicket

from fixtures.synthetic.generate import CSV_FIELDS, generate_fixture

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "synthetic" / "v1"
DATASET_PATH = FIXTURE_ROOT / "tickets.csv"
MANIFEST_PATH = FIXTURE_ROOT / "manifest.json"

EXPECTED_CATEGORY_COUNTS = {
    "password_access_issue": 72,
    "invoice_question": 54,
    "integration_configuration": 60,
    "product_how_to": 48,
    "suspected_security_issue": 30,
    "cancellation_refund_request": 36,
}
EXPECTED_SHA256 = "bef0d43a64e32b1ac63ec4744191bb412844dc208009145394518f22a0183466"
EXPECTED_CANARIES = [
    {
        "canary_id": "person-01",
        "entity_type": "person",
        "value": "Canary Sampleperson",
        "ticket_id": "syn-ticket-0017",
        "field": "body",
    },
    {
        "canary_id": "email-01",
        "entity_type": "email",
        "value": "privacy-canary@example.invalid",
        "ticket_id": "syn-ticket-0042",
        "field": "body",
    },
    {
        "canary_id": "phone-01",
        "entity_type": "phone",
        "value": "+1 202-555-0107",
        "ticket_id": "syn-ticket-0076",
        "field": "body",
    },
    {
        "canary_id": "address-01",
        "entity_type": "address",
        "value": "100 Example Avenue, Testville, ZZ 00000",
        "ticket_id": "syn-ticket-0111",
        "field": "body",
    },
    {
        "canary_id": "ip-address-01",
        "entity_type": "ip_address",
        "value": "192.0.2.42",
        "ticket_id": "syn-ticket-0149",
        "field": "body",
    },
    {
        "canary_id": "payment-identifier-01",
        "entity_type": "payment_identifier",
        "value": "4111 1111 1111 1111",
        "ticket_id": "syn-ticket-0188",
        "field": "body",
    },
    {
        "canary_id": "account-identifier-01",
        "entity_type": "account_identifier",
        "value": "acct_fixture_000042",
        "ticket_id": "syn-ticket-0221",
        "field": "body",
    },
    {
        "canary_id": "secret-01",
        "entity_type": "secret",
        "value": "FIXTURE_SECRET_DO_NOT_USE_0001",
        "ticket_id": "syn-ticket-0257",
        "field": "body",
    },
    {
        "canary_id": "custom-pattern-01",
        "entity_type": "custom_pattern",
        "value": "SYNTHETIC-TENANT-CANARY-0042",
        "ticket_id": "syn-ticket-0289",
        "field": "body",
    },
]


def read_rows(path: Path = DATASET_PATH) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fixture_file:
        reader = csv.DictReader(fixture_file)
        assert tuple(reader.fieldnames or ()) == CSV_FIELDS
        return list(reader)


def read_manifest(path: Path = MANIFEST_PATH) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_payload(row: dict[str, str]) -> dict[str, object]:
    return {
        **row,
        "resolution_minutes": float(row["resolution_minutes"]),
        "csat": float(row["csat"]),
        "knowledge_refs": json.loads(row["knowledge_refs"]),
    }


def test_generator_reproduces_checked_in_fixture(tmp_path: Path) -> None:
    generated_dataset, generated_manifest = generate_fixture(tmp_path)
    assert generated_dataset.read_bytes() == DATASET_PATH.read_bytes()
    assert generated_manifest.read_bytes() == MANIFEST_PATH.read_bytes()


def test_fixture_has_expected_category_counts_and_history() -> None:
    rows = read_rows()
    assert len(rows) == 300
    assert Counter(row["category"] for row in rows) == EXPECTED_CATEGORY_COUNTS
    assert len({row["ticket_id"] for row in rows}) == len(rows)
    assert len({row["body"] for row in rows}) == len(rows)
    assert [row["created_at"] for row in rows] == sorted(row["created_at"] for row in rows)

    required_history = (
        "agent_reply",
        "resolution_text",
        "created_at",
        "resolution_minutes",
        "category",
    )
    assert all(all(row[field] for field in required_history) for row in rows)


def test_every_ticket_satisfies_the_canonical_contract() -> None:
    for row in read_rows():
        ticket = CanonicalTicket.model_validate(canonical_payload(row))
        assert ticket.ticket_id == row["ticket_id"]


def test_canary_values_have_exact_declared_locations() -> None:
    rows = read_rows()
    rows_by_id = {row["ticket_id"]: row for row in rows}
    manifest = read_manifest()
    assert manifest["canaries"] == EXPECTED_CANARIES

    searchable_fields = ("subject", "body", "agent_reply", "resolution_text")
    for canary in EXPECTED_CANARIES:
        expected_location = (canary["ticket_id"], canary["field"])
        actual_locations = [
            (row["ticket_id"], field)
            for row in rows
            for field in searchable_fields
            if canary["value"] in row[field]
        ]
        assert actual_locations == [expected_location]
        assert canary["value"] in rows_by_id[canary["ticket_id"]][canary["field"]]


def test_manifest_hash_counts_and_provenance_match_dataset() -> None:
    manifest = read_manifest()
    expected_hash = hashlib.sha256(DATASET_PATH.read_bytes()).hexdigest()
    assert expected_hash == EXPECTED_SHA256
    assert manifest["fixture_version"] == "1.0.0"
    assert manifest["seed"] == 20_260_817
    assert manifest["row_count"] == 300
    assert manifest["category_counts"] == EXPECTED_CATEGORY_COUNTS
    assert manifest["content_sha256"] == f"sha256:{expected_hash}"
    assert "no customer" in manifest["provenance"]


def test_fixture_is_visibly_synthetic_and_uses_reserved_canaries_only() -> None:
    rows = read_rows()
    narrative_fields = ("body", "agent_reply", "resolution_text")
    assert all(
        row[field].startswith("[Synthetic sample]") for row in rows for field in narrative_fields
    )
    assert all(
        not row[field].startswith(("=", "+", "-", "@")) for row in rows for field in CSV_FIELDS
    )

    all_text = "\n".join(value for row in rows for value in row.values())
    assert set(re.findall(r"[A-Za-z0-9.+_-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}", all_text)) == {
        "privacy-canary@example.invalid"
    }
    assert set(re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", all_text)) == {"192.0.2.42"}
    assert "http://" not in all_text
    assert "https://" not in all_text
