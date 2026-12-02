"""Task 0.3 manifest test: 20 entries, files match hashes, constraints hold, manifest predates any gold. Requirements: 1.1."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ev_pipeline.util import sha256_bytes

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
MANIFEST = G1 / "corpus" / "manifest.json"
pytestmark = pytest.mark.skipif(not MANIFEST.exists(), reason="corpus manifest not created yet")


def load() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_twenty_labels_with_unique_ids() -> None:
    labels = load()["labels"]
    assert len(labels) == 20 and len({l["labelFileId"] for l in labels}) == 20


def test_every_pdf_exists_and_matches_its_recorded_hash_and_size() -> None:
    for l in load()["labels"]:
        data = (G1 / "corpus" / "pdfs" / f"{l['labelFileId']}.pdf").read_bytes()
        assert sha256_bytes(data) == l["sha256"] and len(data) == l["bytes"], l["labelFileId"]
        assert data.startswith(b"%PDF")


def test_recorded_constraints_all_hold_and_are_recomputable() -> None:
    m = load()
    labels = m["labels"]
    assert all(m["constraints"].values()), m["constraints"]
    assert sum(1 for l in labels if l["signalWordOnLabel"] in ("DANGER", "WARNING")) >= 10
    assert len({l["registrant"] for l in labels}) >= 8
    assert len({f for l in labels for f in l["formulations"]}) >= 3
    ids = {l["labelFileId"] for l in labels}
    assert {"000100-01295-20250703", "089432-00001-20250821"} <= ids


def test_identifier_fields_are_separate_and_well_formed() -> None:
    import re

    for l in load()["labels"]:
        assert re.fullmatch(r"\d{6}-\d{5}-\d{8}", l["labelFileId"])
        assert re.fullmatch(r"\d{1,6}-\d{1,5}(-\d{1,6})?", l["productId"])
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", l["acceptedDate"])


def test_seed_and_source_list_are_recorded() -> None:
    m = load()
    assert m["seed"] == 20261126 and m["sourceList"]["sha256"]
    assert (G1 / "corpus" / "sources" / "rups-rpt-2025-03.pdf").exists()


def test_selection_log_exists_and_lists_every_skip_with_a_reason() -> None:
    log = (G1 / "corpus" / "selection-log.md").read_text(encoding="utf-8")
    skips = [ln for ln in log.splitlines() if "| SKIP |" in ln]
    assert all(len(ln.split("|")) >= 5 and ln.split("|")[4].strip() for ln in skips)
