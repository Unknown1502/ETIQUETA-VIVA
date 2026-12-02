"""Human annotation packages for G1 (docs/16 §3-4). This module never creates annotations: it creates EMPTY templates,
validates what people typed, freezes submissions, and converts submitted CSV into gold JSONL.

Nothing here reads parser output. The statement list is whatever the human reviewer typed after reading the original PDF.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
from ev_pipeline.match.index import guide_key  # noqa: E402
from ev_pipeline.match.normalize import key, neg_count, numbers  # noqa: E402
from ev_pipeline.segment.statements import split_sentences  # noqa: E402
from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

ANN = HERE / "annotation"
GOLD = HERE / "gold"
CORPUS = HERE / "corpus"
GUIDE_DIR = ROOT / "data" / "guide" / "STGPL-2e-2024-12"

COVERED = ("SIGNAL", "KOOROC", "RUP", "MISUSE", "FIRST_AID", "PRECAUTIONARY", "PPE", "ENV", "PHYSCHEM", "STORAGE")
INELIGIBLE_SECTIONS = ("AG_USE", "DIRECTIONS", "OTHER")
SECTIONS = COVERED + INELIGIBLE_SECTIONS
ELIGIBILITY = ("ELIGIBLE", "INELIGIBLE", "AMBIGUOUS")
MATCH_STATUS = ("GUIDE_EXACT", "GUIDE_SPAN", "NO_GUIDE_EQUIVALENT", "NOT_APPLICABLE")
PAGE_STATUS = ("HAS_ELIGIBLE", "NO_ELIGIBLE", "EPA_LETTER", "UNREADABLE")
ROUTES = ("SWALLOWED", "SKIN", "EYES", "INHALED")
DECISIONS = ("CONFIRMED", "NEEDS_ADJUDICATION")
STATEMENT_FIELDS = ["pdf_page", "section", "eligibility", "english_text", "route", "list_header_row", "guide_entry_id", "match_status", "reviewer_decision", "notes"]
PAGE_FIELDS = ["pdf_page", "page_status", "notes"]
LABEL_REVIEW_FIELDS = ["signal_word_on_label", "signal_word_pdf_page", "notes"]
SIGNAL_WORDS = ("DANGER", "WARNING", "CAUTION", "NONE_PRINTED")
REVIEWERS = {"reviewer-a": "annotator-A", "reviewer-b": "reviewer-B"}
ATTESTATION = (
    "I read the original PDF and the EPA Spanish Translation Guide directly. These annotations were typed by me. "
    "They were not copied or pre-filled from parser or matcher output, and I did not see the other reviewer's annotations for this label before submitting."
)
ADJ_FIELDS = ["label_file_id", "row_ref_a", "row_ref_b", "issue_types", "a_summary", "b_summary", "decision", "final_eligibility", "final_section",
              "final_guide_entry_id", "final_match_status", "final_text", "final_page", "adjudicator_role", "adjudicated_on", "notes", "statements_a_sha16", "statements_b_sha16"]
ADJ_DECISIONS = ("ACCEPT_A", "ACCEPT_B", "CUSTOM")
ADJ_ROLES = ("adjudicator", "PO")


# --------------------------------------------------------------------------- guide lookup
class Guide:
    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self.entries = entries
        self.by_id = {e["entryId"]: e for e in entries}
        self.by_key: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for e in entries:
            if e.get("en") and e.get("es") and not e.get("isTemplate"):
                self.by_key[guide_key(e["en"])].append(e)
        self.span_keys = {k: v for k, v in self.by_key.items() if len(split_sentences(v[0]["en"].lstrip("- "))) >= 2}

    def ambiguous(self, k: str) -> bool:
        return len({e["esSha256"] for e in self.by_key.get(k, [])}) > 1


# --------------------------------------------------------------------------- reading
def _read_csv(path: Path, fields: list[str]) -> tuple[list[dict[str, str]], list[str]]:
    problems: list[str] = []
    if not path.exists():
        return [], [f"{path.name} is missing"]
    with path.open(encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != fields:
            return [], [f"{path.name}: header must be exactly {fields}, found {rd.fieldnames}"]
        rows = []
        for n, r in enumerate(rd, 1):
            clean = {k: (v or "").strip() for k, v in r.items() if k is not None}
            clean["_n"] = str(n)
            rows.append(clean)
    return rows, problems


def read_statements(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    rows, problems = _read_csv(path, STATEMENT_FIELDS)
    return [r for r in rows if any(r[k] for k in STATEMENT_FIELDS)], problems


def read_pages(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    return _read_csv(path, PAGE_FIELDS)


def read_label_review(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    return _read_csv(path, LABEL_REVIEW_FIELDS)


def validate_label_review(rows: list[dict[str, str]], pages_total: int) -> list[dict[str, Any]]:
    if len(rows) != 1:
        return [issue("ERROR", "LABEL_REVIEW", "label_review.csv must have exactly one data row")]
    r = rows[0]
    if not r["signal_word_on_label"]:
        return [issue("PENDING", "SIGNAL_PENDING", "label_review.csv: signal_word_on_label not recorded")]
    out = []
    if r["signal_word_on_label"] not in SIGNAL_WORDS:
        out.append(issue("ERROR", "SIGNAL_WORD", f"signal_word_on_label must be one of {SIGNAL_WORDS}"))
    if r["signal_word_on_label"] != "NONE_PRINTED" and (not r["signal_word_pdf_page"].isdigit() or not 1 <= int(r["signal_word_pdf_page"]) <= pages_total):
        out.append(issue("ERROR", "SIGNAL_PAGE", "signal_word_pdf_page must be the PDF page where the signal word is printed"))
    return out


def issue(level: str, code: str, msg: str, row: int | None = None) -> dict[str, Any]:
    return {"level": level, "code": code, "row": row, "message": msg}


# --------------------------------------------------------------------------- row validation
def validate_rows(rows: list[dict[str, str]], pages_total: int, guide: Guide) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    present = {int(r["_n"]) for r in rows}
    for r in rows:
        n = int(r["_n"])

        def err(code: str, msg: str) -> None:
            out.append(issue("ERROR", code, msg, n))

        page = r["pdf_page"]
        if not page.isdigit() or not (1 <= int(page) <= pages_total):
            err("PAGE", f"pdf_page must be 1..{pages_total}, got {page!r}")
        if r["section"] not in SECTIONS:
            err("SECTION", f"section must be one of {SECTIONS}, got {r['section']!r}")
        if r["eligibility"] not in ELIGIBILITY:
            err("ELIGIBILITY", f"eligibility must be one of {ELIGIBILITY}")
        if not r["english_text"] or "\n" in r["english_text"] or len(r["english_text"]) < 2:
            err("TEXT", "english_text must be one non-empty single-line statement")
        if r["match_status"] not in MATCH_STATUS:
            err("MATCH_STATUS", f"match_status must be one of {MATCH_STATUS}")
        if r["reviewer_decision"] not in DECISIONS:
            err("DECISION", f"reviewer_decision must be one of {DECISIONS}")
        if r["route"] and r["route"] not in ROUTES:
            err("ROUTE", f"route must be blank or one of {ROUTES}")
        if r["list_header_row"]:
            if not r["list_header_row"].isdigit() or int(r["list_header_row"]) not in present or int(r["list_header_row"]) >= n:
                err("LIST_HEADER", "list_header_row must be the number of an earlier row in this file")
        el, ms, eid = r["eligibility"], r["match_status"], r["guide_entry_id"]
        if el == "ELIGIBLE":
            if r["section"] not in COVERED:
                err("ELIGIBLE_SECTION", f"an ELIGIBLE statement must be in a guide-covered section {COVERED}")
            if ms == "NOT_APPLICABLE":
                err("MATCH_STATUS", "ELIGIBLE rows need GUIDE_EXACT, GUIDE_SPAN or NO_GUIDE_EQUIVALENT")
        if el == "INELIGIBLE" and (ms != "NOT_APPLICABLE" or eid):
            err("INELIGIBLE_MATCH", "INELIGIBLE rows must have match_status NOT_APPLICABLE and no guide_entry_id")
        if el == "AMBIGUOUS" and r["reviewer_decision"] != "NEEDS_ADJUDICATION":
            err("AMBIGUOUS_DECISION", "AMBIGUOUS rows must have reviewer_decision NEEDS_ADJUDICATION")
        if ms in ("GUIDE_EXACT", "GUIDE_SPAN"):
            if not eid:
                err("ENTRY_MISSING", f"{ms} needs a guide_entry_id")
            elif eid not in guide.by_id:
                err("ENTRY_UNKNOWN", f"guide_entry_id {eid} does not exist in entries.json")
        elif eid:
            err("ENTRY_UNEXPECTED", f"guide_entry_id given but match_status is {ms}")
        if ms == "GUIDE_EXACT" and eid in guide.by_id and not any(
            x["entryId"] == eid for x in guide.by_key.get(key(r["english_text"]), [])
        ):
            err("EXACT_CLAIM_FALSE", f"claimed GUIDE_EXACT {eid} but the normalized text is not equal to that entry's English")
        if ms == "GUIDE_EXACT" and guide.ambiguous(key(r["english_text"])):
            err("EXACT_AMBIGUOUS", "this English maps to different Spanish in the guide (ambiguous): use NO_GUIDE_EQUIVALENT and say so in notes")
        if el == "ELIGIBLE" and ms == "NO_GUIDE_EQUIVALENT":
            k = key(r["english_text"])
            if k in guide.by_key and not guide.ambiguous(k):
                err("MISSED_EQUIVALENT", f"an exact guide entry exists ({guide.by_key[k][0]['entryId']}); record it instead of NO_GUIDE_EQUIVALENT")
    out += _validate_spans(rows, guide)
    out += _missed_spans(rows, guide)
    return out


def _validate_spans(rows: list[dict[str, str]], guide: Guide) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    run: list[dict[str, str]] = []

    def close() -> None:
        nonlocal run
        if not run:
            return
        eid = run[0]["guide_entry_id"]
        e = guide.by_id.get(eid)
        if e is not None:
            target = guide_key(e["en"])
            acc: list[str] = []  # RAW row texts: the engine joins raw text and normalizes once, because key() drops a trailing period
            for r in run:
                acc.append(r["english_text"])
                k = key(" ".join(acc))
                if k == target:
                    acc = []
                elif not target.startswith(k):
                    out.append(issue("ERROR", "SPAN_MISMATCH", f"consecutive GUIDE_SPAN rows for {eid} do not join into the guide English", int(run[0]["_n"])))
                    acc = []
                    break
            if acc:
                out.append(issue("ERROR", "SPAN_INCOMPLETE", f"GUIDE_SPAN rows for {eid} do not cover the whole multi-sentence entry", int(run[0]["_n"])))
        run = []

    for r in rows:
        if r["match_status"] == "GUIDE_SPAN" and (not run or run[0]["guide_entry_id"] == r["guide_entry_id"]):
            run.append(r)
        else:
            close()
            if r["match_status"] == "GUIDE_SPAN":
                run = [r]
    close()
    return out


def _missed_spans(rows: list[dict[str, str]], guide: Guide) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    cand = [r for r in rows if r["eligibility"] == "ELIGIBLE" and r["match_status"] == "NO_GUIDE_EQUIVALENT"]
    for k, refs in guide.span_keys.items():
        n = len(split_sentences(refs[0]["en"].lstrip("- ")))
        for i in range(len(cand) - n + 1):
            win = cand[i : i + n]
            if int(win[-1]["_n"]) - int(win[0]["_n"]) != n - 1 or len({w["pdf_page"] for w in win}) != 1:
                continue
            if key(" ".join(w["english_text"] for w in win)) == k and not guide.ambiguous(k):
                out.append(issue("ERROR", "MISSED_SPAN", f"rows {win[0]['_n']}-{win[-1]['_n']} together equal guide entry {refs[0]['entryId']}", int(win[0]["_n"])))
    return out


def validate_pages(pages: list[dict[str, str]], rows: list[dict[str, str]], total: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: dict[int, dict[str, str]] = {}
    for p in pages:
        if not p["pdf_page"].isdigit() or not 1 <= int(p["pdf_page"]) <= total:
            out.append(issue("ERROR", "PAGE_ROW", f"pages.csv has an invalid page {p['pdf_page']!r}"))
            continue
        if int(p["pdf_page"]) in seen:
            out.append(issue("ERROR", "PAGE_DUP", f"page {p['pdf_page']} appears twice in pages.csv"))
        seen[int(p["pdf_page"])] = p
    for pg in range(1, total + 1):
        if pg not in seen:
            out.append(issue("ERROR", "PAGE_MISSING", f"pages.csv has no row for page {pg}"))
    by_page: dict[int, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        if r["pdf_page"].isdigit():
            by_page[int(r["pdf_page"])].append(r)
    for pg, p in sorted(seen.items()):
        st = p["page_status"]
        el = [r for r in by_page.get(pg, []) if r["eligibility"] in ("ELIGIBLE", "AMBIGUOUS")]
        if st == "":
            out.append(issue("PENDING", "PAGE_UNREVIEWED", f"page {pg} has no page_status"))
        elif st not in PAGE_STATUS:
            out.append(issue("ERROR", "PAGE_STATUS", f"page {pg}: page_status must be one of {PAGE_STATUS}"))
        elif st == "HAS_ELIGIBLE" and not el:
            out.append(issue("ERROR", "PAGE_NO_ROWS", f"page {pg} is HAS_ELIGIBLE but no ELIGIBLE/AMBIGUOUS row is recorded for it"))
        elif st in ("NO_ELIGIBLE", "EPA_LETTER") and el:
            out.append(issue("ERROR", "PAGE_HAS_ROWS", f"page {pg} is {st} but {len(el)} ELIGIBLE/AMBIGUOUS row(s) are recorded for it"))
        elif st == "UNREADABLE":
            out.append(issue("PENDING", "PAGE_UNREADABLE", f"page {pg} is UNREADABLE: needs a documented PO decision (corpus is frozen)"))
    return out


# --------------------------------------------------------------------------- packages
def frozen_labels() -> list[dict[str, Any]]:
    return json.loads((CORPUS / "FROZEN.json").read_text(encoding="utf-8"))["labels"]


def package_dir(reviewer: str, label_id: str) -> Path:
    return ANN / reviewer / label_id


def make_package(reviewer: str, label: dict[str, Any]) -> str:
    """Create an EMPTY package. Never overwrites a file that already holds human work."""
    d = package_dir(reviewer, label["labelFileId"])
    d.mkdir(parents=True, exist_ok=True)
    if (d / "SUBMISSION.json").exists():
        return "kept (submitted)"
    meta = {
        "schemaVersion": "1.0.0", "reviewer": reviewer, "role": REVIEWERS[reviewer], "labelFileId": label["labelFileId"],
        "labelRegNo": label["labelRegNo"], "productId": label["productId"], "queryRegNo": label["queryRegNo"], "labelVersion": label["acceptedDate"],
        "pdf": f"../../../corpus/pdfs/{label['pdffile']}", "pdfSha256": label["pdfSha256"], "pages": label["pages"], "sourceUrl": label["sourceUrl"],
        "frozenCorpusSha256": json.loads((CORPUS / "FROZEN.json").read_text(encoding="utf-8"))["contentSha256"],
    }
    (d / "label.json").write_text(pretty_json(meta), encoding="utf-8")
    kept = []
    sp, pp = d / "statements.csv", d / "pages.csv"
    if sp.exists() and sp.stat().st_size > len(",".join(STATEMENT_FIELDS)) + 4:
        kept.append("statements.csv")
    else:
        with sp.open("w", encoding="utf-8-sig", newline="") as fh:
            csv.writer(fh).writerow(STATEMENT_FIELDS)
    lp = d / "label_review.csv"
    lrows = read_label_review(lp)[0] if lp.exists() else []
    if not (lrows and any(lrows[0][k] for k in LABEL_REVIEW_FIELDS)):
        with lp.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(LABEL_REVIEW_FIELDS)
            w.writerow(["", "", ""])
    existing = read_pages(pp)[0] if pp.exists() else []
    if existing and any(r["page_status"] or r["notes"] for r in existing):
        kept.append("pages.csv")
    else:
        with pp.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(PAGE_FIELDS)
            for pg in range(1, label["pages"] + 1):
                w.writerow([pg, "", ""])
    (d / "README.md").write_text(package_readme(meta), encoding="utf-8")
    return "kept " + ",".join(kept) if kept else "created"


def record_templates() -> Path:
    """Record the SHA-256 of every package file as generated and still equal to the empty template. A file whose hash later differs
    from this baseline holds human edits. Entries are only added for files that are still pristine; this never records edited files."""
    p = ANN / "GENERATED.json"
    doc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"schemaVersion": "1.0.0", "note": "Baseline hashes of EMPTY generated templates.", "packages": {}}
    empty_stmt = sha256_bytes(("\ufeff" + ",".join(STATEMENT_FIELDS) + "\r\n").encode("utf-8"))
    for rev in REVIEWERS:
        for d in sorted((ANN / rev).glob("*")) if (ANN / rev).exists() else []:
            key_ = f"{rev}/{d.name}"
            if key_ in doc["packages"] or not (d / "statements.csv").exists():
                continue
            if sha256_bytes((d / "statements.csv").read_bytes()) == empty_stmt:
                doc["packages"][key_] = {"emptyStatementsSha256": empty_stmt, "pagesCsvSha256": sha256_bytes((d / "pages.csv").read_bytes()),
                                         "generatedOn": date.today().isoformat()}
    p.write_text(pretty_json(doc), encoding="utf-8")
    return p


def package_readme(m: dict[str, Any]) -> str:
    return f"""# Annotation package: {m['labelFileId']} ({m['role']})

| | |
|---|---|
| EPA label file | `{m['labelFileId']}` |
| Registration number on this label | {m['labelRegNo']} (product {m['productId']}, queried as {m['queryRegNo']}) |
| Label version (EPA accepted date) | {m['labelVersion']} |
| Original PDF | `{m['pdf']}` ({m['pages']} pages, sha256 `{m['pdfSha256'][:16]}…`) |
| EPA source | {m['sourceUrl']} |

Fill in `pages.csv` (one row per PDF page) and `statements.csv` (one row per statement). Read the PDF directly.
Page numbers are 1-based PDF page numbers, counting the EPA acceptance-letter pages.
The rules are in `benchmark/g1/ANNOTATION-GUIDE.md`. When finished: `python benchmark/g1/annotate.py check {m['reviewer']} {m['labelFileId']}`
then `python benchmark/g1/annotate.py submit {m['reviewer']} {m['labelFileId']} --attest`.

**These files start empty on purpose.** Do not paste parser or matcher output into them.
"""


def write_gold(label_id: str, rows: list[dict[str, Any]]) -> Path:
    """Serialise gold rows deterministically. The validator recomputes this text and rejects any hand-edited gold file."""
    GOLD.mkdir(parents=True, exist_ok=True)
    p = GOLD / f"{label_id}.jsonl"
    p.write_text("".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    return p


def package_hashes(d: Path) -> dict[str, str]:
    return {n: sha256_bytes((d / n).read_bytes()) for n in ("label.json", "pages.csv", "statements.csv", "label_review.csv") if (d / n).exists()}


def load_package(reviewer: str, label: dict[str, Any], guide: Guide) -> dict[str, Any]:
    d = package_dir(reviewer, label["labelFileId"])
    st: dict[str, Any] = {"dir": d, "exists": d.exists(), "rows": [], "pages": [], "issues": [], "submission": None, "submission_ok": False, "status": "MISSING"}
    if not d.exists():
        return st
    rows, p1 = read_statements(d / "statements.csv")
    pages, p2 = read_pages(d / "pages.csv")
    lrev, p3 = read_label_review(d / "label_review.csv")
    st["rows"], st["pages"], st["label_review"] = rows, pages, (lrev[0] if len(lrev) == 1 else None)
    st["issues"] = [issue("ERROR", "FILE", m) for m in p1 + p2 + p3]
    if not p1 + p2 + p3:
        st["issues"] += validate_rows(rows, label["pages"], guide) + validate_pages(pages, rows, label["pages"]) + validate_label_review(lrev, label["pages"])
    sub = d / "SUBMISSION.json"
    if sub.exists():
        s = json.loads(sub.read_text(encoding="utf-8"))
        st["submission"] = s
        cur = package_hashes(d)
        ok = s.get("hashes") == cur and s.get("attestation", {}).get("text") == ATTESTATION and s.get("labelFileId") == label["labelFileId"]
        st["submission_ok"] = ok
        st["status"] = "SUBMITTED" if ok else "SUBMITTED_THEN_CHANGED"
    else:
        reviewed = sum(1 for p in pages if p["page_status"])
        st["status"] = "NOT_STARTED" if not rows and reviewed == 0 else "IN_PROGRESS"
    return st


def submit(reviewer: str, label: dict[str, Any], guide: Guide, attest: bool, today: str | None = None) -> list[str]:
    if not attest:
        return ["--attest is required: " + ATTESTATION]
    st = load_package(reviewer, label, guide)
    errs = [f"{i['code']}: {i['message']}" + (f" (row {i['row']})" if i["row"] else "") for i in st["issues"] if i["level"] in ("ERROR", "PENDING")]
    if not st["rows"]:
        errs.append("statements.csv has no rows: a label with no eligible statements is implausible; record the statements you found")
    if errs:
        return errs
    d = st["dir"]
    (d / "SUBMISSION.json").write_text(
        pretty_json({"schemaVersion": "1.0.0", "labelFileId": label["labelFileId"], "reviewer": reviewer, "role": REVIEWERS[reviewer],
                     "submittedOn": today or date.today().isoformat(), "attestation": {"text": ATTESTATION, "attested": True}, "hashes": package_hashes(d),
                     "rows": len(st["rows"])}), encoding="utf-8")
    return []
