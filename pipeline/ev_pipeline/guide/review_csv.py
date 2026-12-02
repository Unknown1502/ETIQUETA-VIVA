"""CSV workflow for human guide verification (docs/10 §2.5, DATA-006).

`export_sheets` writes two spreadsheets (clean pairings, flagged pairings) plus a README. Every reviewer column is blank.
`import_sheets` reads the human-filled sheets and records decisions through `verify.apply_verification`.
Neither function decides anything: a decision exists only if a person typed it into the CSV.
"""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
from typing import Any

from ev_pipeline.guide.verify import ROLES, apply_verification

FIELDS = [
    "entry_id", "guide_section", "pdf_page", "source_pdf", "english_phrase", "spanish_phrase",
    "extraction_status", "extraction_flags", "auto_check_numerals_ok", "auto_check_negation_on_both_sides", "template_candidate",
    "current_status", "en_sha256", "es_sha256",
    "reviewer_verdict", "reviewer_role", "reviewed_on", "pairing_override_confirmed", "reviewer_notes",
]
REVIEWER_COLS = ("reviewer_verdict", "reviewer_role", "reviewed_on", "pairing_override_confirmed", "reviewer_notes")
CLEAN, FLAGGED = "guide-verification-clean.csv", "guide-verification-flagged.csv"


def _row(e: dict[str, Any], source: dict[str, Any]) -> dict[str, str]:
    c = e["autoChecks"]
    return {
        "entry_id": e["entryId"], "guide_section": e["section"], "pdf_page": str(e["page"]),
        "source_pdf": f"{source['file']} (sha256 {source['sha256'][:16]}…, page {e['page']})",
        "english_phrase": e["en"], "spanish_phrase": e["es"],
        "extraction_status": e["pairing"], "extraction_flags": ";".join(e["pairingFlags"]),
        "auto_check_numerals_ok": "yes" if c["numeralsInEnglishAppearInSpanish"] else "NO",
        "auto_check_negation_on_both_sides": "yes" if c["negationPresentOnBothSides"] else "NO",
        "template_candidate": "yes (never matches; needs DEC-008 template rule)" if e["isTemplate"] else "no",
        "current_status": e["verification"]["status"], "en_sha256": e["enSha256"], "es_sha256": e["esSha256"],
        **{k: "" for k in REVIEWER_COLS},
    }


def export_sheets(entries: list[dict[str, Any]], source: dict[str, Any], out_dir: Path) -> dict[str, int]:
    out_dir.mkdir(parents=True, exist_ok=True)
    groups = {CLEAN: [e for e in entries if e["pairing"] == "POSITIONAL_OK"], FLAGGED: [e for e in entries if e["pairing"] != "POSITIONAL_OK"]}
    for name, rows in groups.items():
        with (out_dir / name).open("w", encoding="utf-8-sig", newline="") as fh:  # BOM so spreadsheet apps show accents correctly
            w = csv.DictWriter(fh, FIELDS)
            w.writeheader()
            for e in sorted(rows, key=lambda e: e["entryId"]):
                w.writerow(_row(e, source))
    (out_dir / "README.md").write_text(README, encoding="utf-8")
    return {name: len(rows) for name, rows in groups.items()}


def import_sheets(csv_paths: list[Path], entries_path: Path) -> dict[str, Any]:
    import json

    entries = {e["entryId"]: e for e in json.loads(entries_path.read_text(encoding="utf-8"))["entries"]}
    decisions: list[dict[str, Any]] = []
    errors: list[str] = []
    for p in csv_paths:
        sha = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
        with p.open(encoding="utf-8-sig", newline="") as fh:
            for n, row in enumerate(csv.DictReader(fh), 2):
                verdict = (row.get("reviewer_verdict") or "").strip().upper()
                if not verdict:
                    continue
                where = f"{p.name}:{n} {row.get('entry_id')}"
                e = entries.get(row.get("entry_id", ""))
                if e is None:
                    errors.append(f"{where}: unknown entry")
                    continue
                if verdict not in ("VERIFIED", "REJECTED"):
                    errors.append(f"{where}: reviewer_verdict must be VERIFIED or REJECTED (or blank), got {verdict!r}")
                    continue
                role, date = (row.get("reviewer_role") or "").strip(), (row.get("reviewed_on") or "").strip()
                if role not in ROLES:
                    errors.append(f"{where}: reviewer_role must be one of {sorted(ROLES)}")
                    continue
                if (row.get("english_phrase"), row.get("spanish_phrase")) != (e["en"], e["es"]) or (row.get("en_sha256"), row.get("es_sha256")) != (e["enSha256"], e["esSha256"]):
                    errors.append(f"{where}: the row's text/hash differs from the current entry (stale or edited sheet); re-export and re-review")
                    continue
                override = (row.get("pairing_override_confirmed") or "").strip().upper() == "YES"
                if verdict == "VERIFIED" and e["isTemplate"]:
                    errors.append(f"{where}: template candidates cannot be verified here (DEC-008 template rule required)")
                    continue
                if verdict == "VERIFIED" and e["pairing"] != "POSITIONAL_OK" and not (override and (row.get("reviewer_notes") or "").strip()):
                    errors.append(f"{where}: flagged pairing needs pairing_override_confirmed=YES and a note describing the PDF check")
                    continue
                decisions.append(
                    {"entryId": e["entryId"], "status": verdict, "verifiedBy": role, "verifiedAt": date, "seenEnSha256": e["enSha256"],
                     "seenEsSha256": e["esSha256"], "pairingOverride": override and e["pairing"] != "POSITIONAL_OK",
                     "note": f"{(row.get('reviewer_notes') or '').strip()} [sheet {p.name} sha {sha}]".strip()}
                )
    if errors:
        return {"applied": None, "errors": errors}
    seen: set[str] = set()
    for d in decisions:
        if d["entryId"] in seen:
            return {"applied": None, "errors": [f"entry {d['entryId']} has more than one verdict across the sheets"]}
        seen.add(d["entryId"])
    try:
        counts = apply_verification(entries_path, decisions) if decisions else {"VERIFIED": 0, "REJECTED": 0}
    except ValueError as exc:
        return {"applied": None, "errors": [str(exc)]}
    return {"applied": counts, "errors": []}


README = """# Guide verification sheets

Two spreadsheets, same columns. **Every reviewer column is blank. Nothing here is verified.**

| File | Contents |
|---|---|
| `guide-verification-clean.csv` | Entries whose English and Spanish quotes paired cleanly by position. Still unverified. |
| `guide-verification-flagged.csv` | Entries with an extraction/pairing flag (count mismatch, misalignment, page split, unpaired). Never indexable until a person confirms them. |

## For each row, with the guide PDF open at `pdf_page`
1. Check that `english_phrase` and `spanish_phrase` equal the PDF exactly, and that they are the *same row* of the table (not neighbours).
2. Check every numeral in the English appears in the Spanish. Check a negation in the English has a negation in the Spanish. The `auto_check_*` columns are only hints.
3. Fill `reviewer_verdict` = `VERIFIED` or `REJECTED`, `reviewer_role` = `ES-reviewer` or `SAF-reviewer`, `reviewed_on` = `YYYY-MM-DD`.
4. Flagged rows: you may verify only if you confirmed the pairing against the PDF. Then set `pairing_override_confirmed` = `YES` and describe the check in `reviewer_notes`.
5. Leave a row blank to leave it unreviewed. Do **not** edit the phrase or hash columns: edited or stale rows are refused.

Template candidates are never matched, whatever the verdict.

## Record the decisions
`python benchmark/g1/annotate.py guide-import data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv`

Decisions go into `../verification.json` (append-only) and are re-applied on every guide rebuild only while the extracted text is unchanged.
Nothing is verified unless a person typed it into these sheets.
"""
