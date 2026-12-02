"""Guide verification CSV workflow and persistence (user requirement 2). Requirements: 4.3, 4.4 (DATA-006).

Synthetic entries use placeholder tokens, never invented Spanish. Real-corpus tests check the partition and that nothing is pre-verified.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from ev_pipeline.guide import review_csv as R
from ev_pipeline.guide.ingest import hash_side
from ev_pipeline.guide.verify import apply_verification, load_records, reapply
from ev_pipeline.match.index import build_index

GUIDE = Path(__file__).resolve().parents[2] / "data" / "guide" / "STGPL-2e-2024-12"
SOURCE = {"file": "stgpl-2e.pdf", "sha256": "ab" * 32}


def entry(eid: str, en: str, es: str, ok: bool = True, tpl: bool = False) -> dict:
    return {
        "entryId": eid, "section": "6.5.3", "page": 13, "en": en, "es": es, "enSha256": hash_side(en), "esSha256": hash_side(es),
        "isTemplate": tpl, "pairing": "POSITIONAL_OK" if ok else "FLAGGED", "pairingFlags": [] if ok else ["COUNT_MISMATCH_IN_SUBSECTION"],
        "autoChecks": {"numeralsInEnglishAppearInSpanish": True, "negationPresentOnBothSides": True, "englishNegationCount": 0, "spanishNegationCount": 0},
        "verification": {"status": "NEEDS_MANUAL", "verifiedBy": None, "verifiedAt": None},
    }


@pytest.fixture()
def guide(tmp_path: Path) -> Path:
    ents = [entry("E-1", "english one", "es-token-1"), entry("E-2", "english two", "es-token-2"), entry("E-3", "english three", "es-token-3", ok=False),
            entry("E-4", "english four", "es-token-4", tpl=True)]
    p = tmp_path / "entries.json"
    p.write_text(json.dumps({"entries": ents}), encoding="utf-8")
    return p


def fill(path: Path, edits: dict[str, dict[str, str]]) -> None:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r.update(edits.get(r["entry_id"], {}))
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, R.FIELDS)
        w.writeheader()
        w.writerows(rows)


def export(guide: Path, tmp: Path) -> tuple[Path, Path]:
    ents = json.loads(guide.read_text(encoding="utf-8"))["entries"]
    R.export_sheets(ents, SOURCE, tmp / "sheets")
    return tmp / "sheets" / R.CLEAN, tmp / "sheets" / R.FLAGGED


def test_export_separates_flagged_from_clean_and_leaves_reviewer_columns_blank(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    c = list(csv.DictReader(clean.open(encoding="utf-8-sig")))
    f = list(csv.DictReader(flagged.open(encoding="utf-8-sig")))
    assert {r["entry_id"] for r in c} == {"E-1", "E-2", "E-4"} and {r["entry_id"] for r in f} == {"E-3"}
    for r in c + f:
        assert all(r[k] == "" for k in R.REVIEWER_COLS) and r["current_status"] == "NEEDS_MANUAL"
    assert f[0]["extraction_flags"] == "COUNT_MISMATCH_IN_SUBSECTION" and (tmp_path / "sheets" / "README.md").exists()


def test_import_applies_only_what_a_person_filled_in(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    fill(clean, {"E-1": {"reviewer_verdict": "verified", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01"}})
    res = R.import_sheets([clean, flagged], guide)
    assert res["errors"] == [] and res["applied"] == {"VERIFIED": 1, "REJECTED": 0}
    st = {e["entryId"]: e["verification"]["status"] for e in json.loads(guide.read_text(encoding="utf-8"))["entries"]}
    assert st == {"E-1": "VERIFIED", "E-2": "NEEDS_MANUAL", "E-3": "NEEDS_MANUAL", "E-4": "NEEDS_MANUAL"}
    assert len(load_records(guide.with_name("verification.json"))) == 1


def test_import_with_no_filled_rows_changes_nothing(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    before = guide.read_bytes()
    res = R.import_sheets([clean, flagged], guide)
    assert res["errors"] == [] and res["applied"] == {"VERIFIED": 0, "REJECTED": 0}
    assert guide.read_bytes() == before and not guide.with_name("verification.json").exists()


@pytest.mark.parametrize(
    "edit",
    [
        {"reviewer_verdict": "VERIFIED", "reviewer_role": "Jane Doe", "reviewed_on": "2026-02-01"},
        {"reviewer_verdict": "VERIFIED", "reviewer_role": "ES-reviewer", "reviewed_on": "yesterday"},
        {"reviewer_verdict": "MAYBE", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01"},
        {"reviewer_verdict": "VERIFIED", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01", "spanish_phrase": "edited by hand"},
        {"reviewer_verdict": "VERIFIED", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01", "es_sha256": "0" * 64},
    ],
)
def test_import_refuses_bad_rows_and_writes_nothing(guide: Path, tmp_path: Path, edit: dict) -> None:
    clean, flagged = export(guide, tmp_path)
    fill(clean, {"E-1": edit, "E-2": {"reviewer_verdict": "VERIFIED", "reviewer_role": "SAF-reviewer", "reviewed_on": "2026-02-01"}})
    res = R.import_sheets([clean, flagged], guide)
    assert res["applied"] is None and res["errors"]
    assert not guide.with_name("verification.json").exists()  # all-or-nothing
    assert all(e["verification"]["status"] == "NEEDS_MANUAL" for e in json.loads(guide.read_text(encoding="utf-8"))["entries"])


def test_flagged_entry_needs_explicit_override_and_a_note(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    base = {"reviewer_verdict": "VERIFIED", "reviewer_role": "SAF-reviewer", "reviewed_on": "2026-02-01"}
    fill(flagged, {"E-3": base})
    assert R.import_sheets([clean, flagged], guide)["errors"]
    fill(flagged, {"E-3": {**base, "pairing_override_confirmed": "YES"}})
    assert R.import_sheets([clean, flagged], guide)["errors"]  # still no note
    fill(flagged, {"E-3": {**base, "pairing_override_confirmed": "YES", "reviewer_notes": "checked table row on PDF p.13"}})
    res = R.import_sheets([clean, flagged], guide)
    assert res["errors"] == [] and res["applied"]["VERIFIED"] == 1
    e3 = next(e for e in json.loads(guide.read_text(encoding="utf-8"))["entries"] if e["entryId"] == "E-3")
    assert e3["verification"]["pairingOverride"] is True


def test_template_candidates_cannot_be_verified_through_the_sheets(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    fill(clean, {"E-4": {"reviewer_verdict": "VERIFIED", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01"}})
    assert any("template" in e for e in R.import_sheets([clean, flagged], guide)["errors"])


def test_rejected_verdict_is_recorded_and_never_indexed(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    fill(clean, {"E-1": {"reviewer_verdict": "REJECTED", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01", "reviewer_notes": "pair is misaligned"}})
    assert R.import_sheets([clean, flagged], guide)["applied"] == {"VERIFIED": 0, "REJECTED": 1}
    ents = json.loads(guide.read_text(encoding="utf-8"))["entries"]
    assert build_index(ents).n_entries == 0 and build_index(ents, hypothetical=True).n_entries >= 1


def test_only_verified_entries_reach_the_strict_index(guide: Path, tmp_path: Path) -> None:
    clean, flagged = export(guide, tmp_path)
    fill(clean, {"E-1": {"reviewer_verdict": "VERIFIED", "reviewer_role": "ES-reviewer", "reviewed_on": "2026-02-01"}})
    R.import_sheets([clean, flagged], guide)
    idx = build_index(json.loads(guide.read_text(encoding="utf-8"))["entries"])
    assert {r.entry_id for refs in idx.exact.values() for r in refs} == {"E-1"}


# --------------------------------------------------------------------------- persistence across re-ingestion
def test_decisions_are_reapplied_only_while_the_text_hashes_are_unchanged(guide: Path) -> None:
    apply_verification(guide, [{"entryId": "E-1", "status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-02-01"}])
    records = load_records(guide.with_name("verification.json"))
    fresh = [entry("E-1", "english one", "es-token-1"), entry("E-2", "english two", "es-token-2")]
    assert reapply(fresh, records)["VERIFIED"] == 1 and fresh[0]["verification"]["status"] == "VERIFIED"
    changed = [entry("E-1", "english one", "es-token-1 CHANGED")]
    counts = reapply(changed, records)
    assert counts["INVALIDATED"] == 1 and changed[0]["verification"]["status"] == "NEEDS_MANUAL"
    assert changed[0]["verification"]["invalidatedReason"]


def test_stale_worksheet_hash_is_refused(guide: Path) -> None:
    with pytest.raises(ValueError, match="differs from the current entry"):
        apply_verification(guide, [{"entryId": "E-1", "status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-02-01",
                                    "seenEnSha256": "0" * 64, "seenEsSha256": "1" * 64}])


def test_records_are_append_only_and_the_latest_decision_wins(guide: Path) -> None:
    apply_verification(guide, [{"entryId": "E-1", "status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-02-01"}])
    apply_verification(guide, [{"entryId": "E-1", "status": "REJECTED", "verifiedBy": "SAF-reviewer", "verifiedAt": "2026-02-02"}])
    assert [r["status"] for r in load_records(guide.with_name("verification.json"))] == ["VERIFIED", "REJECTED"]
    assert next(e for e in json.loads(guide.read_text(encoding="utf-8"))["entries"] if e["entryId"] == "E-1")["verification"]["status"] == "REJECTED"


# --------------------------------------------------------------------------- the real extracted guide
ENTRIES = json.loads((GUIDE / "entries.json").read_text(encoding="utf-8"))["entries"]
SRC = json.loads((GUIDE / "source.json").read_text(encoding="utf-8"))


def test_real_export_partitions_all_entries_with_nothing_prefilled(tmp_path: Path) -> None:
    counts = R.export_sheets(ENTRIES, SRC, tmp_path)
    assert counts[R.CLEAN] + counts[R.FLAGGED] == len(ENTRIES) and counts[R.FLAGGED] == sum(1 for e in ENTRIES if e["pairing"] != "POSITIONAL_OK")
    for name in (R.CLEAN, R.FLAGGED):
        rows = list(csv.DictReader((tmp_path / name).open(encoding="utf-8-sig")))
        assert all(all(r[k] == "" for k in R.REVIEWER_COLS) for r in rows)
        for r in rows:  # exact text round-trips unchanged
            e = next(x for x in ENTRIES if x["entryId"] == r["entry_id"])
            assert (r["english_phrase"], r["spanish_phrase"]) == (e["en"], e["es"])
    assert {r["entry_id"] for r in csv.DictReader((tmp_path / R.FLAGGED).open(encoding="utf-8-sig"))} == {e["entryId"] for e in ENTRIES if e["pairing"] != "POSITIONAL_OK"}
