import csv
import json
from pathlib import Path

from resolvelab_worker.privacy import PresidioPrivacyService, redact_csv

REPOSITORY_ROOT = Path(__file__).parents[3]


def test_presidio_redacts_every_synthetic_canary_from_outbound_rows() -> None:
    fixture = REPOSITORY_ROOT / "fixtures/synthetic/v1/tickets.csv"
    manifest = json.loads(
        (REPOSITORY_ROOT / "fixtures/synthetic/v1/manifest.json").read_text(encoding="utf-8")
    )
    result = redact_csv(
        payload=fixture.read_bytes(),
        mapping={"body": "body", "ticket_id": "ticket_id"},
        service=PresidioPrivacyService(),
    )
    outbound = json.dumps(result.rows, sort_keys=True)

    for canary in manifest["canaries"]:
        assert canary["value"] not in outbound
        assert result.entity_counts[canary["entity_type"]] >= 1
    assert len(result.examples) == 3
    assert all("<" in example.text for example in result.examples)


def test_redacted_rows_keep_the_source_shape() -> None:
    fixture = REPOSITORY_ROOT / "fixtures/synthetic/v1/tickets.csv"
    with fixture.open(encoding="utf-8", newline="") as handle:
        source = list(csv.DictReader(handle))
    result = redact_csv(
        payload=fixture.read_bytes(),
        mapping={"body": "body"},
        service=PresidioPrivacyService(),
    )

    assert len(result.rows) == len(source) == 300
    assert result.rows[0].keys() == source[0].keys()
