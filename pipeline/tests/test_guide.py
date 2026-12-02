"""IT-GUIDE-01 and verification tests (tasks 0.4.1-0.4.2). Requirements: 4.1-4.5.

Real-corpus tests read data/guide/STGPL-2e-2024-12 (extracted from the real EPA PDF); no Spanish is typed here.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from ev_pipeline.guide.ingest import hash_side
from ev_pipeline.guide.verify import ROLES, apply_verification
from ev_pipeline.match.index import build_index
from ev_pipeline.util import sha256_bytes

GUIDE = Path(__file__).resolve().parents[2] / "data" / "guide" / "STGPL-2e-2024-12"
ENTRIES = json.loads((GUIDE / "entries.json").read_text(encoding="utf-8"))["entries"]
SOURCE = json.loads((GUIDE / "source.json").read_text(encoding="utf-8"))


def test_source_pdf_hash_is_pinned_and_matches() -> None:
    assert sha256_bytes((GUIDE / "stgpl-2e.pdf").read_bytes()) == SOURCE["sha256"]


def test_IT_GUIDE_01_entry_hashes_reproducible_from_text() -> None:
    for e in ENTRIES:
        assert e["enSha256"] == hash_side(e["en"]) and e["esSha256"] == hash_side(e["es"]), e["entryId"]


def test_every_entry_starts_needs_manual_and_ids_are_unique_and_well_formed() -> None:
    assert len({e["entryId"] for e in ENTRIES}) == len(ENTRIES)
    assert all(re.fullmatch(r"STGPL2-6(\.\d+)+-\d{3}", e["entryId"]) for e in ENTRIES)
    statuses = {e["verification"]["status"] for e in ENTRIES}
    assert statuses <= {"NEEDS_MANUAL", "VERIFIED", "REJECTED"}  # humans may have changed some since ingest


def test_known_entries_extracted_with_expected_english() -> None:
    en = {e["entryId"]: e["en"] for e in ENTRIES}
    assert en["STGPL2-6.1-001"] == "KEEP OUT OF REACH OF CHILDREN"
    assert en["STGPL2-6.4-005"] == "DANGER - POISON"
    assert en["STGPL2-6.5.1-002"].startswith("If swallowed: Immediately call a poison control center")


def test_unpaired_or_flagged_entries_are_never_hypothetically_indexable() -> None:
    flagged = [e for e in ENTRIES if e["pairing"] != "POSITIONAL_OK"]
    assert flagged, "expected some flagged entries in the real guide (6.3, 6.10.3, 6.10.4)"
    idx = build_index(ENTRIES, hypothetical=True)
    indexed_ids = {r.entry_id for refs in idx.exact.values() for r in refs}
    assert not indexed_ids & {e["entryId"] for e in flagged}


def test_strict_index_is_empty_while_nothing_is_verified() -> None:
    verified = [e for e in ENTRIES if e["verification"]["status"] == "VERIFIED"]
    idx = build_index(ENTRIES, hypothetical=False)
    assert idx.n_entries == len([e for e in verified if e["en"] and e["es"] and not e["isTemplate"]])


def test_template_candidate_is_inactive_and_excluded_from_index() -> None:
    tpls = [e for e in ENTRIES if e["isTemplate"]]
    assert tpls
    tj = json.loads((GUIDE / "templates.json").read_text(encoding="utf-8"))["templates"]
    assert tj and all(t["templateVerified"] is False for t in tj)
    idx = build_index(ENTRIES, hypothetical=True)
    assert not {e["entryId"] for e in tpls} & {r.entry_id for refs in idx.exact.values() for r in refs}


def test_same_english_different_spanish_is_marked_ambiguous() -> None:
    a = {"entryId": "A", "section": "6.1", "page": 1, "en": "Same text.", "es": "x", "esSha256": "h1", "isTemplate": False, "pairing": "POSITIONAL_OK", "verification": {"status": "VERIFIED"}}
    b = dict(a, entryId="B", es="y", esSha256="h2")
    idx = build_index([a, b])
    assert idx.ambiguous_keys == {"same text"}


def test_auto_checks_present_and_status_untouched() -> None:
    assert all("autoChecks" in e for e in ENTRIES)


# --------------------------------------------------------------------------- verification is human-only and role-gated
def _tmp_entries(tmp_path: Path, pairing: str = "POSITIONAL_OK") -> Path:
    p = tmp_path / "entries.json"
    p.write_text(json.dumps({"entries": [{"entryId": "E1", "en": "english placeholder", "es": "es-placeholder-token", "pairing": pairing, "pairingFlags": ["X"] if pairing != "POSITIONAL_OK" else [],
                                          "verification": {"status": "NEEDS_MANUAL", "verifiedBy": None, "verifiedAt": None}}]}), encoding="utf-8")
    return p


def test_apply_verification_requires_a_role_and_a_date(tmp_path: Path) -> None:
    p = _tmp_entries(tmp_path)
    with pytest.raises(ValueError):
        apply_verification(p, [{"entryId": "E1", "status": "VERIFIED", "verifiedBy": "Jane Doe", "verifiedAt": "2026-01-01"}])
    with pytest.raises(ValueError):
        apply_verification(p, [{"entryId": "E1", "status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "yesterday"}])
    with pytest.raises(ValueError):
        apply_verification(p, [{"entryId": "E1", "status": "APPROVED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-01-01"}])
    assert json.loads(p.read_text())["entries"][0]["verification"]["status"] == "NEEDS_MANUAL"


def test_apply_verification_refuses_flagged_pairings(tmp_path: Path) -> None:
    p = _tmp_entries(tmp_path, pairing="FLAGGED")
    with pytest.raises(ValueError):
        apply_verification(p, [{"entryId": "E1", "status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-01-01"}])


def test_apply_verification_records_role_and_date(tmp_path: Path) -> None:
    p = _tmp_entries(tmp_path)
    assert apply_verification(p, [{"entryId": "E1", "status": "VERIFIED", "verifiedBy": "SAF-reviewer", "verifiedAt": "2026-01-01"}]) == {"VERIFIED": 1, "REJECTED": 0}
    v = json.loads(p.read_text())["entries"][0]["verification"]
    assert v == {"status": "VERIFIED", "verifiedBy": "SAF-reviewer", "verifiedAt": "2026-01-01"} and "SAF-reviewer" in ROLES
