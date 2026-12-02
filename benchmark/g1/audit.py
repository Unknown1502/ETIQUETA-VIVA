"""Human audit workflow for accepted matches (docs/16 §6).

  python benchmark/g1/audit.py export   -> audit/audit-worksheet.csv  (one row per accepted match, verdict columns BLANK)
  python benchmark/g1/audit.py import   -> audit/audit.jsonl          (only rows a person filled in)

The worksheet shows the label page, the English source, the guide English and Spanish, and the slots. The auditor must not be
the person who wrote the matcher change (two-person rule): the sheet asks for an explicit `auditor_is_matcher_author` = NO.
`import` refuses a worksheet that belongs to a different run, so a stale audit can never count toward the current result.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "pipeline"))
from ev_pipeline.util import sha256_bytes  # noqa: E402

RESULTS = HERE / "results"
AUDIT_DIR = HERE / "audit"
GUIDE_ENTRIES = HERE.parents[1] / "data" / "guide" / "STGPL-2e-2024-12" / "entries.json"
FIELDS = ["run_id", "label_file_id", "statement_id", "status", "pdf_page", "bbox", "english_source", "guide_entry_id", "guide_section", "guide_page",
          "guide_english", "guide_spanish_shown", "slots", "match_sha16", "verdict", "reason", "auditor_role", "audited_on", "auditor_is_matcher_author", "notes"]
VERDICTS = ("CORRECT", "CRITICAL_ERROR")
REASONS = ("negation", "number/unit", "route", "PPE association", "template slot", "wrong entry", "boundary")


def match_hash(m: dict[str, Any]) -> str:
    return sha256_bytes(json.dumps([m["statementIds"], m["status"], m["entryRefs"], m["esSha256"]], sort_keys=True).encode())[:16]


def export() -> int:
    doc = json.loads((RESULTS / "accepted-matches.json").read_text(encoding="utf-8"))
    entries = {e["entryId"]: e for e in json.loads(GUIDE_ENTRIES.read_text(encoding="utf-8"))["entries"]}
    AUDIT_DIR.mkdir(exist_ok=True)
    rows = []
    for lid, ms in sorted(doc["matches"].items()):
        for m in ms:
            a, g = m["audit"], entries[m["entryRefs"][0]]
            rows.append({"run_id": doc["runId"], "label_file_id": lid, "statement_id": m["statementIds"][0], "status": m["status"], "pdf_page": a["page"],
                         "bbox": json.dumps(a["bbox"]), "english_source": a["sourceText"], "guide_entry_id": g["entryId"], "guide_section": g["section"],
                         "guide_page": g["page"], "guide_english": g["en"], "guide_spanish_shown": m["esText"], "slots": "{}", "match_sha16": match_hash(m),
                         **{k: "" for k in ("verdict", "reason", "auditor_role", "audited_on", "auditor_is_matcher_author", "notes")}})
    p = AUDIT_DIR / "audit-worksheet.csv"
    if p.exists() and any(r["verdict"] for r in csv.DictReader(p.open(encoding="utf-8-sig"))):
        sys.stdout.write("worksheet already holds verdicts; not overwriting\n")
        return 1
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, FIELDS)
        w.writeheader()
        w.writerows(rows)
    sys.stdout.write(f"{len(rows)} accepted match(es) to audit; worksheet: {p}\n")
    return 0


def import_audit() -> int:
    doc = json.loads((RESULTS / "accepted-matches.json").read_text(encoding="utf-8"))
    expected = {(lid, m["statementIds"][0]): match_hash(m) for lid, ms in doc["matches"].items() for m in ms}
    p = AUDIT_DIR / "audit-worksheet.csv"
    if not p.exists():
        sys.stdout.write("no worksheet\n")
        return 1
    out, errors = [], []
    for n, r in enumerate(csv.DictReader(p.open(encoding="utf-8-sig", newline="")), 2):
        if not r["verdict"].strip():
            continue
        where = f"row {n} {r['label_file_id']} {r['statement_id']}"
        if r["run_id"] != doc["runId"]:
            errors.append(f"{where}: worksheet is from run {r['run_id']}, current run is {doc['runId']}")
            continue
        if expected.get((r["label_file_id"], r["statement_id"])) != r["match_sha16"]:
            errors.append(f"{where}: the match no longer exists or changed")
            continue
        v = r["verdict"].strip().upper()
        if v not in VERDICTS:
            errors.append(f"{where}: verdict must be CORRECT or CRITICAL_ERROR")
            continue
        if v == "CRITICAL_ERROR" and r["reason"].strip() not in REASONS:
            errors.append(f"{where}: CRITICAL_ERROR needs a reason from {REASONS}")
            continue
        if r["auditor_role"].strip() != "auditor" or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["audited_on"].strip()):
            errors.append(f"{where}: auditor_role must be 'auditor' and audited_on YYYY-MM-DD")
            continue
        if r["auditor_is_matcher_author"].strip().upper() != "NO":
            errors.append(f"{where}: two-person rule: auditor_is_matcher_author must be NO")
            continue
        out.append({"labelFileId": r["label_file_id"], "statementId": r["statement_id"], "runId": r["run_id"], "verdict": v if v == "CORRECT" else f"CRITICAL_ERROR({r['reason'].strip()})",
                    "reason": r["reason"].strip() or None, "auditor": "auditor", "auditedOn": r["audited_on"].strip(), "notes": r["notes"].strip()})
    if errors:
        for e in errors:
            sys.stdout.write(f"REFUSED: {e}\n")
        return 1
    (AUDIT_DIR / "audit.jsonl").write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in out), encoding="utf-8")
    sys.stdout.write(f"{len(out)} verdict(s) written of {len(expected)} accepted match(es)\n")
    return 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["export"]:
        return export()
    if argv[:1] == ["import"]:
        return import_audit()
    sys.stdout.write(__doc__ or "")
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
