"""G1-D: human-review packet integrity tests.

Verifies:
- All 264 Guide entries are represented in the guide-context CSV.
- All 20 corpus labels have a machine-candidates.csv.
- No duplicate or missing packet IDs.
- Every row's source hashes trace back to the frozen corpus and guide.
- No prefilled reviewer decisions anywhere.
- No fabricated approval states.
- No Spanish text in reviewer-facing context-aid packets.
- Frozen inputs (corpus, guide, annotation packages) are unmodified.
- Packet generation is reproducible (a second run produces byte-identical outputs).

Requirements: docs/16 §3-4, SAFE-001, SAFE-012, steering data-provenance.
"""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports" / "g1" / "d"
CORPUS = ROOT / "benchmark" / "g1" / "corpus"
ANN = ROOT / "benchmark" / "g1" / "annotation"
GUIDE_DIR = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
PROPOSED = ROOT / "reports" / "g1" / "implementation" / "seg-v2" / "proposed-matches.jsonl"

EXPECTED_MANIFEST_SHA256 = "1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149"
EXPECTED_GUIDE_PDF_SHA256 = "03af262306614784e5a81f45cfd1e672994c2e0c229e7822da52f24183be3335"


def _sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def manifest():
    return json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def corpus_manifest():
    return json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def guide_entries():
    return json.loads((GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]


@pytest.fixture(scope="module")
def proposed_records():
    return [json.loads(l) for l in PROPOSED.read_text(encoding="utf-8").splitlines() if l.strip()]


# ---------------------------------------------------------------------------
# 1. Source-provenance hashes match frozen inputs
# ---------------------------------------------------------------------------

def test_corpus_manifest_hash_unchanged():
    """Frozen corpus manifest SHA-256 matches the value recorded at G1-A."""
    assert _sha256(CORPUS / "manifest.json") == EXPECTED_MANIFEST_SHA256


def test_guide_pdf_hash_unchanged():
    """Pinned guide PDF SHA-256 is unchanged from the value recorded at G1-A."""
    src = json.loads((GUIDE_DIR / "source.json").read_text(encoding="utf-8"))
    assert src.get("sha256") == EXPECTED_GUIDE_PDF_SHA256


def test_manifest_records_correct_source_hashes(manifest):
    """G1-D manifest captures the same frozen hashes."""
    assert manifest["corpusManifestSha256"] == EXPECTED_MANIFEST_SHA256
    assert manifest["guidePdfSha256"] == EXPECTED_GUIDE_PDF_SHA256


# ---------------------------------------------------------------------------
# 2. All 20 labels represented
# ---------------------------------------------------------------------------

def test_all_20_labels_have_candidate_csv(corpus_manifest, manifest):
    """Every corpus label has a machine-candidates.csv in the G1-D output."""
    expected_ids = {l["labelFileId"] for l in corpus_manifest["labels"]}
    packet_ids = {l["labelFileId"] for l in manifest["labels"]}
    assert packet_ids == expected_ids, f"missing: {expected_ids - packet_ids}"
    for lid in expected_ids:
        assert (OUT / "labels" / lid / "machine-candidates.csv").exists()


def test_no_duplicate_label_ids(manifest):
    ids = [l["labelFileId"] for l in manifest["labels"]]
    assert len(ids) == len(set(ids)), "duplicate labelFileId in manifest"


def test_label_count_is_20(manifest):
    assert len(manifest["labels"]) == 20


# ---------------------------------------------------------------------------
# 3. All 264 Guide entries represented in guide-context.csv
# ---------------------------------------------------------------------------

def test_all_264_guide_entries_in_context_csv(guide_entries):
    rows = list(csv.DictReader(open(OUT / "guide" / "guide-context.csv", encoding="utf-8-sig")))
    expected_ids = {e["entryId"] for e in guide_entries}
    actual_ids = {r["entry_id"] for r in rows}
    assert expected_ids == actual_ids, f"missing: {expected_ids - actual_ids}, extra: {actual_ids - expected_ids}"


def test_no_duplicate_guide_entry_ids():
    rows = list(csv.DictReader(open(OUT / "guide" / "guide-context.csv", encoding="utf-8-sig")))
    ids = [r["entry_id"] for r in rows]
    assert len(ids) == len(set(ids)), "duplicate entry_id in guide-context.csv"


def test_guide_context_source_pdf_hash(guide_entries):
    """Every row in guide-context.csv carries the pinned guide PDF SHA-256."""
    rows = list(csv.DictReader(open(OUT / "guide" / "guide-context.csv", encoding="utf-8-sig")))
    bad = [r["entry_id"] for r in rows if r["source_pdf_sha256"] != EXPECTED_GUIDE_PDF_SHA256]
    assert not bad, f"wrong source_pdf_sha256 for entries: {bad[:5]}"


def test_guide_context_verification_status_all_needs_manual():
    """No guide entry has been verified — all must show NEEDS_MANUAL."""
    rows = list(csv.DictReader(open(OUT / "guide" / "guide-context.csv", encoding="utf-8-sig")))
    wrong = [r["entry_id"] for r in rows if r["current_verification_status"] not in ("NEEDS_MANUAL", "")]
    assert not wrong, f"unexpected verification_status for: {wrong[:5]}"


def test_guide_context_no_verified_or_rejected():
    """Neither VERIFIED nor REJECTED appears in guide-context.csv reviewer columns (there are none)."""
    rows = list(csv.DictReader(open(OUT / "guide" / "guide-context.csv", encoding="utf-8-sig")))
    # guide-context.csv has no reviewer_verdict column — just confirm the field set
    if rows:
        cols = set(rows[0].keys())
        assert "reviewer_verdict" not in cols, "reviewer_verdict must not appear in context-aid output"
        assert "reviewer_role" not in cols
        assert "reviewed_on" not in cols


# ---------------------------------------------------------------------------
# 4. No prefilled reviewer decisions / no fabricated approval states
# ---------------------------------------------------------------------------

def test_machine_candidates_all_proposed_unverified():
    """Every row in every machine-candidates.csv has candidate_status_WARNING = PROPOSED_UNVERIFIED."""
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        for row in csv.DictReader(open(csv_path, encoding="utf-8-sig")):
            assert row["candidate_status_WARNING"].startswith("PROPOSED_UNVERIFIED"), \
                f"{label_dir.name}: unexpected status: {row['candidate_status_WARNING'][:60]}"


def test_machine_candidates_no_reviewer_decision_columns():
    """machine-candidates.csv must not contain reviewer decision columns."""
    forbidden = {"reviewer_verdict", "reviewer_decision", "reviewer_role", "reviewed_on",
                 "verifiedBy", "approvedBy", "confirmed"}
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
        if rows:
            cols = set(rows[0].keys())
            overlap = cols & forbidden
            assert not overlap, f"{label_dir.name}: forbidden columns present: {overlap}"


def test_machine_candidates_guide_verification_status_all_needs_manual():
    """guide_verification_status in every candidate row is NEEDS_MANUAL (no entry is verified)."""
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        for row in csv.DictReader(open(csv_path, encoding="utf-8-sig")):
            status = row.get("guide_verification_status", "")
            assert status in ("NEEDS_MANUAL", ""), \
                f"{label_dir.name}: unexpected guide_verification_status={status!r} row={row.get('candidate_id','')}"


# ---------------------------------------------------------------------------
# 5. No Spanish text in reviewer-facing context-aid packets
# ---------------------------------------------------------------------------

def test_machine_candidates_no_spanish_text_column():
    """machine-candidates.csv must not carry a Spanish text column."""
    spanish_col_names = {"spanish_text", "es_text", "spanish_phrase", "spanish", "translation",
                         "guideSpanishText", "esText"}
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        rows = list(csv.DictReader(open(csv_path, encoding="utf-8-sig")))
        if rows:
            cols = {c.lower() for c in rows[0].keys()}
            overlap = cols & {s.lower() for s in spanish_col_names}
            assert not overlap, f"{label_dir.name}: Spanish column present: {overlap}"


# ---------------------------------------------------------------------------
# 6. Valid source provenance on every candidate row
# ---------------------------------------------------------------------------

def test_machine_candidates_source_sha256_matches_corpus(corpus_manifest):
    """source_document_sha256 in each row matches the PDF hash in the corpus manifest."""
    sha_by_lid = {l["labelFileId"]: l["sha256"] for l in corpus_manifest["labels"]}
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        lid = label_dir.name
        expected_sha = sha_by_lid.get(lid, "")
        for row in csv.DictReader(open(csv_path, encoding="utf-8-sig")):
            assert row["source_document_sha256"] == expected_sha, \
                f"{lid}: source_document_sha256 mismatch (row {row.get('candidate_id','')})"


def test_machine_candidates_guide_entries_sha256_consistent(manifest):
    """Every candidate row carries the same guideEntriesSha256 as the manifest."""
    expected = manifest["guideEntriesSha256"]
    for label_dir in (OUT / "labels").iterdir():
        csv_path = label_dir / "machine-candidates.csv"
        if not csv_path.exists():
            continue
        for row in csv.DictReader(open(csv_path, encoding="utf-8-sig")):
            assert row["guide_entries_sha256"] == expected, \
                f"{label_dir.name}: inconsistent guide_entries_sha256"


def test_manifest_pdf_shas_match_corpus(corpus_manifest, manifest):
    """G1-D manifest's pdfSha256 per label matches the corpus manifest."""
    sha_by_lid = {l["labelFileId"]: l["sha256"] for l in corpus_manifest["labels"]}
    for lbl in manifest["labels"]:
        lid = lbl["labelFileId"]
        assert lbl["pdfSha256"] == sha_by_lid[lid], f"{lid}: pdfSha256 mismatch"


# ---------------------------------------------------------------------------
# 7. Candidate counts match proposed-matches.jsonl
# ---------------------------------------------------------------------------

def test_candidate_counts_match_proposed_records(proposed_records, manifest):
    """proposedCandidates per label in manifest equals the count in proposed-matches.jsonl."""
    from collections import Counter
    counts = Counter()
    for rec in proposed_records:
        counts[rec["sourceLabelId"]] += 1
    for lbl in manifest["labels"]:
        lid = lbl["labelFileId"]
        assert lbl["proposedCandidates"] == counts.get(lid, 0), \
            f"{lid}: manifest says {lbl['proposedCandidates']} candidates, jsonl has {counts.get(lid,0)}"


def test_total_candidate_count(proposed_records, manifest):
    """Sum of proposedCandidates across labels equals the total result-object count in proposed-matches.jsonl."""
    total = sum(l["proposedCandidates"] for l in manifest["labels"])
    assert total == len(proposed_records) == 405


# ---------------------------------------------------------------------------
# 8. Frozen inputs are unmodified
# ---------------------------------------------------------------------------

def test_frozen_corpus_pdfs_unmodified(corpus_manifest):
    """All 20 frozen PDFs match their recorded SHA-256 (belt-and-suspenders beyond freeze.py check)."""
    for lbl in corpus_manifest["labels"]:
        pdf = CORPUS / "pdfs" / f"{lbl['labelFileId']}.pdf"
        assert pdf.exists(), f"frozen PDF missing: {lbl['labelFileId']}"
        assert _sha256(pdf) == lbl["sha256"], f"PDF hash changed: {lbl['labelFileId']}"


def test_annotation_packages_unmodified():
    """All empty annotation packages have statements.csv still at their generated baseline hash."""
    gen = json.loads((ANN / "GENERATED.json").read_text(encoding="utf-8"))
    for key, meta in gen["packages"].items():
        p = ANN / key / "statements.csv"
        if not p.exists():
            continue
        if (ANN / key / "SUBMISSION.json").exists():
            continue  # submitted; human edits are expected
        actual = _sha256(p)
        assert actual == meta["emptyStatementsSha256"], \
            f"annotation package {key}/statements.csv appears edited without SUBMISSION.json"


def test_guide_entries_json_unmodified():
    """Guide entries.json is unmodified (all entries still NEEDS_MANUAL)."""
    entries = json.loads((GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]
    verified = [e["entryId"] for e in entries if (e.get("verification") or {}).get("status") == "VERIFIED"]
    assert not verified, f"some guide entries appear VERIFIED without human review: {verified[:5]}"


# ---------------------------------------------------------------------------
# 9. Reproducibility
# ---------------------------------------------------------------------------

def test_packet_generation_is_reproducible():
    """Running generate_packets.py again produces byte-identical CSVs (deterministic output)."""
    # Read current hashes
    mfst = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    before = {
        "guide": mfst["guideContextCsvSha256"],
        **{l["labelFileId"]: l["machineCandidatesCsvSha256"] for l in mfst["labels"]},
    }
    # Re-run the generator
    result = subprocess.run(
        [sys.executable, str(OUT / "generate_packets.py")],
        cwd=str(ROOT),
        capture_output=True, text=True, timeout=60,
    )
    assert result.returncode == 0, f"generator failed:\n{result.stderr}"
    # Read new hashes
    mfst2 = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    after = {
        "guide": mfst2["guideContextCsvSha256"],
        **{l["labelFileId"]: l["machineCandidatesCsvSha256"] for l in mfst2["labels"]},
    }
    assert before == after, f"non-reproducible outputs: {set(k for k in before if before[k] != after.get(k))}"


# ---------------------------------------------------------------------------
# 10. G1 gate is still INCOMPLETE; G1-E was not started
# ---------------------------------------------------------------------------

def test_g1_decision_still_incomplete(manifest):
    assert manifest["g1Decision"] == "INCOMPLETE"


def test_g1_human_annotations_still_zero(manifest):
    assert manifest["humanAnnotationsSubmitted"] == 0
    assert manifest["humanGoldAnnotations"] == 0
    assert manifest["guideVerifiedEntries"] == 0


def test_g1e_not_started():
    """G1-E output directory must not exist."""
    g1e = ROOT / "reports" / "g1" / "e"
    assert not g1e.exists(), "G1-E output directory exists — G1-E was started without instruction"
