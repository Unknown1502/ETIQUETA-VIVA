"""G1-D: generate human-review context-aid packets.

Writes to reports/g1/d/ only. Never touches:
  - benchmark/g1/corpus/     (frozen PDFs and manifest)
  - benchmark/g1/gold/       (adjudication, agreement)
  - benchmark/g1/results/    (official gate result)
  - benchmark/g1/annotation/ (reviewer packages)
  - data/guide/              (guide entries, verification sheets)

Outputs per label in reports/g1/d/labels/{labelFileId}/:
  machine-candidates.csv   -- proposed match results for that label (UNVERIFIED, context only)

Outputs for the guide in reports/g1/d/guide/:
  guide-context.csv        -- all 264 entries with auto-checks and counts of proposed corpus uses

Top-level outputs in reports/g1/d/:
  manifest.json            -- packet manifest with hashes, counts, source hashes
  REVIEWER-INSTRUCTIONS.md -- reviewer instructions (plain text, not a machine decision)

Usage (from repository root):
  python reports/g1/d/generate_packets.py
  python reports/g1/d/generate_packets.py --check   # verify integrity only, no writes

Protection: the script reads FROZEN.json and verifies the corpus manifest hash before writing
anything. If any protected input has changed, it refuses and exits non-zero.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # repository root
sys.path.insert(0, str(ROOT / "pipeline"))

OUT = ROOT / "reports" / "g1" / "d"
CORPUS = ROOT / "benchmark" / "g1" / "corpus"
GUIDE_DIR = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
PROPOSED = ROOT / "reports" / "g1" / "implementation" / "seg-v2" / "proposed-matches.jsonl"
V2_RESULTS = ROOT / "reports" / "g1" / "implementation" / "seg-v2" / "results.json"
OFFICIAL_G1 = ROOT / "benchmark" / "g1" / "results" / "g1-results.json"
ANN = ROOT / "benchmark" / "g1" / "annotation"

# Expected hashes (G1-C reconciliation confirmed values)
EXPECTED_MANIFEST_SHA256 = "1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149"
EXPECTED_GUIDE_PDF_SHA256 = "03af262306614784e5a81f45cfd1e672994c2e0c229e7822da52f24183be3335"

CANDIDATE_FIELDS = [
    "candidate_status_WARNING",
    "label_file_id",
    "source_document_sha256",
    "physical_page",
    "printed_page",
    "section",
    "route",
    "english_source_text",
    "match_method",
    "guide_entry_ids",
    "guide_section",
    "guide_pdf_page",
    "guide_english_text",
    "guide_pairing",
    "guide_verification_status",
    "guard_negation",
    "guard_numbers",
    "guard_units",
    "guard_route",
    "guard_scope",
    "segmentation_ops",
    "statement_confidence",
    "matcher_version",
    "segmentation_rules",
    "normalization",
    "source_corpus_manifest_sha256",
    "guide_entries_sha256",
    "candidate_id",
]

GUIDE_CONTEXT_FIELDS = [
    "entry_id",
    "guide_section",
    "pdf_page",
    "source_pdf_sha256",
    "english_phrase",
    "extraction_status",
    "extraction_flags",
    "auto_check_numerals_ok",
    "auto_check_negation_on_both_sides",
    "template_candidate",
    "current_verification_status",
    "proposed_corpus_uses",
    "proposed_label_ids",
    "en_sha256",
    "es_sha256",
]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _protect_check() -> list[str]:
    """Return error strings if any protected input has an unexpected hash."""
    problems = []
    actual_manifest = _sha256(CORPUS / "manifest.json")
    if actual_manifest != EXPECTED_MANIFEST_SHA256:
        problems.append(f"corpus manifest SHA-256 changed: expected {EXPECTED_MANIFEST_SHA256[:16]}… got {actual_manifest[:16]}…")
    src = json.loads((GUIDE_DIR / "source.json").read_text(encoding="utf-8"))
    actual_guide_pdf = src.get("sha256", "")
    if actual_guide_pdf != EXPECTED_GUIDE_PDF_SHA256:
        problems.append(f"guide PDF SHA-256 changed: expected {EXPECTED_GUIDE_PDF_SHA256[:16]}… got {actual_guide_pdf[:16]}…")
    # Confirm frozen annotation packages are unmodified (statements.csv still empty)
    gen = json.loads((ANN / "GENERATED.json").read_text(encoding="utf-8"))
    for key, meta in gen["packages"].items():
        p = ANN / key / "statements.csv"
        if p.exists():
            actual = _sha256(p)
            if actual != meta["emptyStatementsSha256"] and not (ANN / key / "SUBMISSION.json").exists():
                problems.append(f"annotation package {key}/statements.csv appears edited without a SUBMISSION.json — cannot proceed")
    return problems


def _load_proposed() -> list[dict]:
    return [json.loads(l) for l in PROPOSED.read_text(encoding="utf-8").splitlines() if l.strip()]


def _load_guide_entries() -> list[dict]:
    return json.loads((GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]


def _plain(v) -> str:
    """Render a scalar or list-of-scalars from the JSONL as a plain string."""
    if isinstance(v, list):
        return "|".join(str(x) for x in v)
    return "" if v is None else str(v)


def _candidate_row(rec: dict) -> dict:
    guards = rec.get("guards") or {}
    return {
        "candidate_status_WARNING": "PROPOSED_UNVERIFIED — machine output only; not a reviewer decision",
        "label_file_id": rec.get("sourceLabelId", ""),
        "source_document_sha256": rec.get("sourceDocumentSha256", ""),
        "physical_page": rec.get("physicalPage", ""),
        "printed_page": rec.get("printedPage", ""),
        "section": rec.get("section", ""),
        "route": rec.get("route") or "",
        "english_source_text": rec.get("englishSourceText", ""),
        "match_method": rec.get("matchMethod", ""),
        "guide_entry_ids": "|".join(rec.get("guideEntryIds") or []),
        "guide_section": rec.get("guideSection", ""),
        "guide_pdf_page": str(rec.get("guidePage", "")),
        "guide_english_text": rec.get("guideEnglishText", ""),
        "guide_pairing": _plain(rec.get("guidePairing")),
        "guide_verification_status": _plain(rec.get("guideVerification")),
        "guard_negation": guards.get("G-NEG", ""),
        "guard_numbers": guards.get("G-NUM", ""),
        "guard_units": guards.get("G-UNIT", ""),
        "guard_route": guards.get("G-ROUTE", ""),
        "guard_scope": guards.get("G-SCOPE", ""),
        "segmentation_ops": "|".join(rec.get("segmentationOps") or []),
        "statement_confidence": _plain(rec.get("statementConfidence")),
        "matcher_version": rec.get("matcherVersion", ""),
        "segmentation_rules": rec.get("segmentationRules", ""),
        "normalization": rec.get("normalization", ""),
        "source_corpus_manifest_sha256": rec.get("guideCorpusVersion", ""),
        "guide_entries_sha256": rec.get("guideEntriesSha256", ""),
        "candidate_id": rec.get("candidateId", ""),
    }


def generate(dry_run: bool = False) -> dict:
    """Generate all packets. Returns a summary dict."""
    problems = _protect_check()
    if problems:
        for p in problems:
            print(f"PROTECTION ERROR: {p}", file=sys.stderr)
        sys.exit(2)

    recs = _load_proposed()
    guide_entries = _load_guide_entries()
    guide_by_id = {e["entryId"]: e for e in guide_entries}

    # Group proposed records by label
    by_label: dict[str, list[dict]] = {}
    for rec in recs:
        lid = rec.get("sourceLabelId", "UNKNOWN")
        by_label.setdefault(lid, []).append(rec)

    # Count proposed uses per guide entry
    entry_uses: dict[str, list[str]] = {}
    for rec in recs:
        for eid in (rec.get("guideEntryIds") or []):
            entry_uses.setdefault(eid, []).append(rec.get("sourceLabelId", ""))

    if dry_run:
        return {
            "dryRun": True,
            "proposedRecords": len(recs),
            "labelsWithProposed": len(by_label),
            "protectionErrors": problems,
        }

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "labels").mkdir(exist_ok=True)
    (OUT / "guide").mkdir(exist_ok=True)

    label_manifests = []

    # 1. Per-label machine-candidates.csv
    manifest_data = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))["labels"]
    for lbl in manifest_data:
        lid = lbl["labelFileId"]
        label_dir = OUT / "labels" / lid
        label_dir.mkdir(exist_ok=True)
        rows = sorted(by_label.get(lid, []), key=lambda r: (r.get("physicalPage", 0), r.get("candidateId", "")))
        out_csv = label_dir / "machine-candidates.csv"
        with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, CANDIDATE_FIELDS)
            w.writeheader()
            for rec in rows:
                w.writerow(_candidate_row(rec))
        label_manifests.append({
            "labelFileId": lid,
            "pdfSha256": lbl["sha256"],
            "proposedCandidates": len(rows),
            "machineCandidatesCsvSha256": _sha256(out_csv),
        })

    # 2. Guide context CSV
    guide_ctx_csv = OUT / "guide" / "guide-context.csv"
    with guide_ctx_csv.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, GUIDE_CONTEXT_FIELDS)
        w.writeheader()
        for e in sorted(guide_entries, key=lambda e: e["entryId"]):
            uses = entry_uses.get(e["entryId"], [])
            w.writerow({
                "entry_id": e["entryId"],
                "guide_section": e["section"],
                "pdf_page": str(e["page"]),
                "source_pdf_sha256": e.get("sourceDocumentSha256") or EXPECTED_GUIDE_PDF_SHA256,
                "english_phrase": e["en"],
                "extraction_status": e.get("pairing", ""),
                "extraction_flags": ";".join(e.get("pairingFlags") or []),
                "auto_check_numerals_ok": "yes" if (e.get("autoChecks") or {}).get("numeralsInEnglishAppearInSpanish") else "NO",
                "auto_check_negation_on_both_sides": "yes" if (e.get("autoChecks") or {}).get("negationPresentOnBothSides") else "NO",
                "template_candidate": "yes" if e.get("isTemplate") else "no",
                "current_verification_status": (e.get("verification") or {}).get("status", ""),
                "proposed_corpus_uses": str(len(uses)),
                "proposed_label_ids": "|".join(sorted(set(uses))),
                "en_sha256": e.get("enSha256", ""),
                "es_sha256": e.get("esSha256", ""),
            })

    # 3. Manifest
    v2 = json.loads(V2_RESULTS.read_text(encoding="utf-8"))
    official = json.loads(OFFICIAL_G1.read_text(encoding="utf-8"))
    mfst = {
        "schemaVersion": "1.0.0",
        "generatedBy": "reports/g1/d/generate_packets.py",
        "purpose": "Human-review context aid. Machine output only. No reviewer decisions are pre-filled or suggested.",
        "g1Decision": official["decision"],
        "corpusManifestSha256": EXPECTED_MANIFEST_SHA256,
        "guidePdfSha256": EXPECTED_GUIDE_PDF_SHA256,
        "guideEntriesSha256": v2["inputs"]["guideEntriesSha256"],
        "proposedMatchResultObjects": v2["totals"]["proposedMatchResults"],
        "proposedMatchStatements": v2["totals"]["proposedMatchStatements"],
        "guideEntries": len(guide_entries),
        "guideVerifiedEntries": 0,
        "humanAnnotationsSubmitted": 0,
        "humanGoldAnnotations": 0,
        "labels": label_manifests,
        "guideContextCsvSha256": _sha256(guide_ctx_csv),
        "reviewerInstructionsSha256": "",  # filled after writing
        "note": (
            "All proposed candidates have candidateStatus=PROPOSED_UNVERIFIED. "
            "No Spanish text is included in these packets. "
            "Reviewer decisions must come from reading the original PDF and Guide PDF directly."
        ),
    }

    # 4. Reviewer instructions
    instr = _reviewer_instructions(v2, guide_entries)
    instr_path = OUT / "REVIEWER-INSTRUCTIONS.md"
    instr_path.write_text(instr, encoding="utf-8")
    mfst["reviewerInstructionsSha256"] = _sha256(instr_path)

    mfst_path = OUT / "manifest.json"
    mfst_path.write_text(json.dumps(mfst, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    mfst["manifestSha256"] = _sha256(mfst_path)
    # Rewrite with self-hash
    mfst_path.write_text(json.dumps(mfst, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")

    return mfst


def _reviewer_instructions(v2: dict, guide_entries: list[dict]) -> str:
    n_clean = sum(1 for e in guide_entries if e.get("pairing") == "POSITIONAL_OK" and not e.get("isTemplate"))
    n_flagged = sum(1 for e in guide_entries if e.get("pairing") != "POSITIONAL_OK" and not e.get("isTemplate"))
    n_templates = sum(1 for e in guide_entries if e.get("isTemplate"))
    return f"""# G1 Reviewer Instructions

Generated by: `reports/g1/d/generate_packets.py`
G1 decision: {v2['gatePreliminary']['decision']} (unchanged)
Human-verified guide entries: 0 of {len(guide_entries)}
Human-submitted annotations: 0 of 20

---

## Status of all materials

**Nothing in these packets is a reviewer decision.** All machine-proposed candidates are labelled
`PROPOSED_UNVERIFIED`. No Spanish text is included. No guide entry is pre-verified. No annotation
row is pre-filled. The reviewer must read the original label PDF and the guide PDF directly.

---

## Work packages

### H1 — DEC-001 confirmation (Product Owner, 1 h)

Confirm the 60% gate threshold in `docs/20-open-decisions-and-risks.md` DEC-001.
The threshold is currently a proposal. The gate cannot produce a final PASS decision
until a human records this confirmation.

### H2 — Guide entry verification, clean pairings ({n_clean} entries, ~3–5 h)

File: `data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv`

For each row:
1. Open the guide PDF (`data/guide/STGPL-2e-2024-12/stgpl-2e.pdf`) at the page shown in `pdf_page`.
2. Confirm `english_phrase` and `spanish_phrase` equal the PDF exactly and are from the same table row.
3. Check every numeral in English appears in Spanish. Check a negation in English has a negation in Spanish.
4. Fill `reviewer_verdict` = `VERIFIED` or `REJECTED`, `reviewer_role` = `ES-reviewer` or `SAF-reviewer`,
   `reviewed_on` = `YYYY-MM-DD`.
5. Leave a row blank to leave it unreviewed.

Do NOT edit the phrase or hash columns. An edited row is refused on import.

Record decisions: `python benchmark/g1/annotate.py guide-import data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv`

### H3 — Guide entry verification, flagged pairings ({n_flagged} entries, ~2 h)

File: `data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv`

Same procedure as H2 but every flagged row requires extra care:
- Confirm the pairing against the PDF visually.
- Set `pairing_override_confirmed` = `YES` and describe the check in `reviewer_notes`.
- Without an override and a note, flagged rows cannot be marked VERIFIED.

{n_templates} template candidates are listed in the flagged sheet. They cannot be verified here
(DEC-008 template rule required) — mark them `REJECTED` or leave blank.

### H4 — Gold annotation, Annotator A (20 labels, estimated 10–15 h)

Packages: `benchmark/g1/annotation/reviewer-a/<labelFileId>/`

For each label:
1. Open the original PDF (`benchmark/g1/corpus/pdfs/<labelFileId>.pdf`).
2. Fill `pages.csv`: one row per PDF page, `page_status` = HAS_ELIGIBLE / NO_ELIGIBLE / EPA_LETTER / UNREADABLE.
3. Fill `statements.csv`: one row per statement you find in a guide-covered section.
   - Columns: `pdf_page`, `section`, `eligibility`, `english_text`, `route`, `list_header_row`,
     `guide_entry_id`, `match_status`, `reviewer_decision`, `notes`.
   - See `benchmark/g1/ANNOTATION-GUIDE.md` for definitions of every column and value.
4. Fill `label_review.csv`: record the signal word printed on the label and its page.
5. Check: `python benchmark/g1/annotate.py check reviewer-a <labelFileId>`
6. Submit: `python benchmark/g1/annotate.py submit reviewer-a <labelFileId> --attest`

**Do not paste parser output or the machine-candidates.csv content into statements.csv.**
The machine-candidates.csv in `reports/g1/d/labels/<labelFileId>/` is context only.
You may use it to find candidate guide entries faster, but every decision must come from
reading the PDF and guide PDF directly. The machine is often wrong; a near match is NOT a match.

**What counts as a guide match:**
- The statement English equals the guide entry English exactly (ignoring case, trailing period,
  quote style, whitespace). A near match is `NO_GUIDE_EQUIVALENT` with a note.
- Use `GUIDE_EXACT` for one-sentence matches, `GUIDE_SPAN` when consecutive sentences equal one entry.

**What to do with UNREADABLE pages:**
- Mark `page_status = UNREADABLE` in pages.csv and add a note.
- Do not add statement rows for unreadable pages.
- An UNREADABLE page status blocks submission and needs a PO decision.

**How to distinguish source absence from extraction failure:**
- Source absence: the PDF page genuinely has no eligible statement in that section.
  Record `NO_ELIGIBLE` for that page. No statement row needed.
- Extraction failure: the page has statements but the text layer is garbled or missing.
  You can still read the page visually. Record statements from visual reading.
  Mark `page_status = UNREADABLE` only if the page truly cannot be read at all.

**How to report ambiguity:**
- When you cannot decide eligibility, section, or whether a statement matches a guide entry:
  set `eligibility = AMBIGUOUS`, `reviewer_decision = NEEDS_ADJUDICATION`, describe in `notes`.
- Ambiguous rows block submission and go to the adjudicator.

**How to flag safety-critical mismatches:**
- If a machine-proposed guide entry changes a number, unit, negation or PPE requirement
  compared to the label statement, the match is wrong. Record `NO_GUIDE_EQUIVALENT`.
- Never choose a "close" entry. The reviewer decides; the machine does not.

**How to record a rejected match:**
- If the machine proposed an entry you judge wrong: record `NO_GUIDE_EQUIVALENT` in `match_status`,
  leave `guide_entry_id` blank, and add a note describing why the machine's candidate is wrong.
  This is a valuable annotation. It helps identify parser or matcher defects.

### H5 — Gold annotation, Reviewer B (4 selected labels, ~3–5 h)

Packages: `benchmark/g1/annotation/reviewer-b/<labelFileId>/`
Selected labels: see `benchmark/g1/review/reviewer-b-selection.json`

Same procedure as H4. Reviewer B must not see Reviewer A's annotations for a label before submitting it.
Extension order if the 20% statement share is not met: see the same selection file.

### H6 — Adjudication

After both reviewers submit: `python benchmark/g1/annotate.py adjudication-sheet`
The adjudicator fills `gold/adjudication.csv`, then: `python benchmark/g1/annotate.py import`

### H7 — Human audit of accepted matches

After `run.py` accepts matches: `python benchmark/g1/audit.py export`
The auditor (not the matcher author) fills verdicts per accepted match.
Then: `python benchmark/g1/audit.py import`

---

## Context-aid files in this directory

These files contain machine output only. They are reference aids, not answers.

| File | Contents |
|---|---|
| `reports/g1/d/labels/<labelFileId>/machine-candidates.csv` | Proposed match candidates for that label. All rows are PROPOSED_UNVERIFIED. No Spanish text. |
| `reports/g1/d/guide/guide-context.csv` | All 264 guide entries with auto-check results and count of proposed corpus uses. |

The `machine-candidates.csv` for each label shows:
- Which statements the parser found and which guide entries the machine proposed.
- `guard_negation`, `guard_numbers`, `guard_units`, `guard_route`: the machine's safety check results (PASS/FAIL/n/a).
- `guide_verification_status`: always `NEEDS_MANUAL` — no entry is verified.
- `guide_pairing`: `POSITIONAL_OK` or a flag. Flagged entries need extra human scrutiny.

---

## Governance blockers (must be resolved before G1 can reach PASS)

| Blocker | Reference | Status |
|---|---|---|
| DEC-001: 60% threshold confirmation | `docs/20` DEC-001 | OPEN — PO must record |
| DEC-008: template instantiation rules | `docs/20` DEC-008 | OPEN — {n_templates} template candidates cannot match |
| Reviewer qualifications not recorded | `docs/16` §6 | OPEN — role names (ES-reviewer, SAF-reviewer) are accepted; personal identity is not stored |
| Two-person rule for audit | `docs/16` §6 | OPEN — auditor must not be the matcher author |
| G2 (user validation) | `docs/20`, README | OPEN — no user organisation contacted; unrelated to G1 |

---

## Recommended order

**Pilot first (optional but strongly recommended before committing to the full 10–15 h):**
See `HUMAN-WORKFLOW.md` §Pilot. Three labels (P1–P3) take ~6–9 h and give a human-grounded
early signal on whether the 60% gate is achievable. The machine diagnostics suggest it may not be.

**Full order:** H2/H3 in parallel with H4 → H5 (must not see H4) → H6 → run → H7 → final run.

---

## Commands reference

```bash
# Check current state
python benchmark/g1/validate.py

# Guide verification (H2/H3)
python benchmark/g1/annotate.py guide-export        # re-export (already done; safe to re-run)
python benchmark/g1/annotate.py guide-import \\
    data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv \\
    data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv

# Gold annotation (H4/H5), per label
python benchmark/g1/annotate.py check  reviewer-a <labelFileId>
python benchmark/g1/annotate.py submit reviewer-a <labelFileId> --attest

# Adjudication (H6)
python benchmark/g1/annotate.py adjudication-sheet
python benchmark/g1/annotate.py agreement
python benchmark/g1/annotate.py import

# Final run
python benchmark/g1/validate.py    # must exit 0 before run.py
python benchmark/g1/run.py

# Audit (H7)
python benchmark/g1/audit.py export
python benchmark/g1/audit.py import
python benchmark/g1/run.py         # final run with audit
```
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--check", action="store_true", help="verify protection only, do not write")
    args = parser.parse_args()
    result = generate(dry_run=args.check)
    if args.check:
        print("Protection check passed. Ready to generate.")
    else:
        labels_done = len(result.get("labels", []))
        print(f"Generated: {labels_done} label candidate CSVs, 1 guide context CSV, 1 manifest, 1 instruction file.")
        print(f"Output directory: {OUT}")
