"""Guide verification (docs/10 §2.5, task 0.4.2).

`verification.json` is the HUMAN-OWNED, append-only audit trail. `entries.json` is derived: `reapply` copies the latest valid
decision onto each entry. A decision is valid only while the entry's English and Spanish hashes still equal the hashes the
reviewer saw; if the extracted text changes, the decision is dropped and the entry returns to NEEDS_MANUAL.

`apply_verification` is the ONLY code path that records VERIFIED. It refuses without a reviewer role and a date, refuses entries
with pairing flags unless the reviewer explicitly confirmed the pairing against the PDF (`pairingOverride`), and refuses to run
if the text the reviewer saw differs from the current text. Nothing in the matcher, benchmark or hooks calls it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROLES = {"ES-reviewer", "SAF-reviewer"}
STATUSES = {"VERIFIED", "REJECTED"}
NEEDS = {"status": "NEEDS_MANUAL", "verifiedBy": None, "verifiedAt": None}


def render_worksheet(entries: list[dict[str, Any]], out: Path) -> None:
    """Legacy Markdown worksheet. The CSV workflow in review_csv.py is the supported path."""
    lines = ["# Guide verification worksheet (human review required)", "", "Use the CSV workflow in `verification/` to record verdicts.", ""]
    for e in entries:
        lines += [f"## {e['entryId']} (PDF page {e['page']})", f"- EN: {e['en']}", f"- ES: {e['es']}", ""]
    out.write_text("\n".join(lines), encoding="utf-8")


def _records_path(entries_path: Path) -> Path:
    return entries_path.with_name("verification.json")


def load_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return list(json.loads(path.read_text(encoding="utf-8")).get("records", []))


def reapply(entries: list[dict[str, Any]], records: list[dict[str, Any]]) -> dict[str, int]:
    """Set each entry's verification from the latest record whose text hashes still match. Returns counts, incl. invalidated."""
    latest: dict[str, dict[str, Any]] = {}
    for r in records:  # file order is chronological (append-only)
        latest[r["entryId"]] = r
    n = {"VERIFIED": 0, "REJECTED": 0, "INVALIDATED": 0}
    for e in entries:
        rec = latest.get(e["entryId"])
        if rec is None:
            e["verification"] = dict(NEEDS)
        elif rec.get("enSha256") == e.get("enSha256") and rec.get("esSha256") == e.get("esSha256"):
            e["verification"] = {"status": rec["status"], "verifiedBy": rec["verifiedBy"], "verifiedAt": rec["verifiedAt"]}
            if rec.get("pairingOverride"):
                e["verification"]["pairingOverride"] = True
            n[rec["status"]] += 1
        else:
            e["verification"] = dict(NEEDS)
            e["verification"]["invalidatedReason"] = "extracted text changed after review"
            n["INVALIDATED"] += 1
    return n


def apply_verification(entries_path: Path, decisions: list[dict[str, Any]], records_path: Path | None = None) -> dict[str, int]:
    """decisions: [{entryId, status, verifiedBy (role), verifiedAt (YYYY-MM-DD), seenEnSha256?, seenEsSha256?, pairingOverride?, note?}]."""
    rec_path = records_path or _records_path(entries_path)
    doc = json.loads(entries_path.read_text(encoding="utf-8"))
    by_id = {e["entryId"]: e for e in doc["entries"]}
    records = load_records(rec_path)
    new: list[dict[str, Any]] = []
    n = {"VERIFIED": 0, "REJECTED": 0}
    for d in decisions:  # validate everything before writing anything
        if d["status"] not in STATUSES:
            raise ValueError(f"status must be VERIFIED or REJECTED, got {d['status']!r}")
        if d.get("verifiedBy") not in ROLES:
            raise ValueError(f"verifiedBy must be a role in {sorted(ROLES)} (not a person's name)")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d.get("verifiedAt", "")):
            raise ValueError("verifiedAt must be YYYY-MM-DD")
        e = by_id.get(d["entryId"])
        if e is None:
            raise ValueError(f"unknown entry {d['entryId']}")
        if d.get("seenEnSha256") is not None and (d["seenEnSha256"] != e.get("enSha256") or d.get("seenEsSha256") != e.get("esSha256")):
            raise ValueError(f"{e['entryId']}: the text the reviewer saw differs from the current entry (stale worksheet)")
        if d["status"] == "VERIFIED":
            if e.get("pairing") != "POSITIONAL_OK" and not d.get("pairingOverride"):
                raise ValueError(f"{e['entryId']} has pairing flags {e.get('pairingFlags')}; verify only with an explicit pairingOverride after checking the PDF")
            if not e.get("en") or not e.get("es"):
                raise ValueError(f"{e['entryId']} has an empty side and cannot be verified")
        new.append(
            {
                "entryId": e["entryId"], "status": d["status"], "verifiedBy": d["verifiedBy"], "verifiedAt": d["verifiedAt"],
                "enSha256": e.get("enSha256"), "esSha256": e.get("esSha256"), "pairingOverride": bool(d.get("pairingOverride")),
                "note": d.get("note", ""),
            }
        )
        n[d["status"]] += 1
    records += new
    rec_path.write_text(json.dumps({"schemaVersion": "1.0.0", "note": "Human-owned, append-only.", "records": records}, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    reapply(doc["entries"], records)
    entries_path.write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return n
