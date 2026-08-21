"""The committed portfolio text artifacts are deterministic and aggregate-only."""

import json
import subprocess
import sys
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[3]


def test_portfolio_text_evidence_regenerates_exactly(tmp_path: Path) -> None:
    # The executable and script are fixed repository paths; only the isolated output path varies.
    completed = subprocess.run(  # noqa: S603
        [
            sys.executable,
            str(REPOSITORY_ROOT / "scripts/generate-portfolio-evidence.py"),
            "--output-dir",
            str(tmp_path),
        ],
        cwd=REPOSITORY_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr

    for filename in ("sample-implementation-brief.md", "public-regression-summary.md"):
        expected = (REPOSITORY_ROOT / "docs/evidence" / filename).read_bytes()
        generated = (tmp_path / filename).read_bytes()
        assert generated == expected, filename


def test_portfolio_text_evidence_contains_no_ticket_or_canary_values() -> None:
    synthetic_manifest = json.loads(
        (REPOSITORY_ROOT / "fixtures/synthetic/v1/manifest.json").read_text(encoding="utf-8")
    )
    contents = "\n".join(
        (REPOSITORY_ROOT / "docs/evidence" / filename).read_text(encoding="utf-8")
        for filename in ("sample-implementation-brief.md", "public-regression-summary.md")
    )

    assert "SYN-0001" not in contents
    assert "[Synthetic sample]" not in contents
    assert "not a production benchmark" in contents
    for canary in synthetic_manifest["canaries"]:
        assert canary["value"] not in contents
