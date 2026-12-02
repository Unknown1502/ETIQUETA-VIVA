"""Adjudication worksheet and final gold construction (docs/16 §4). Reads only submitted human CSV; never invents a row.

Final gold for a label = reviewer A's rows, with every A/B disagreement and every AMBIGUOUS row replaced by the recorded human
adjudication. A disagreement or ambiguity without a recorded decision leaves the label unresolved, so no gold file is written.
"""

from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agreement as AG  # noqa: E402
import annotation as AN  # noqa: E402

from ev_pipeline.match.normalize import key, neg_count, numbers  # noqa: E402

ADJ_FIELDS = ["label_file_id", "row_ref_a", "row_ref_b", "issue_types", "a_summary", "b_summary", "decision", "final_eligibility", "final_section",
              "final_guide_entry_id", "final_match_status", "final_text", "final_page", "adjudicator_role", "adjudicated_on", "notes",
              "a_rows_sha16", "b_rows_sha16"]
ADJ_DECISIONS = ("ACCEPT_A", "ACCEPT_B", "CUSTOM")
ADJ_ROLES = ("adjudicator", "PO")


def adj_path() -> Path:
    return AN.GOLD / "adjudication.csv"


def read_adjudication() -> list[dict[str, str]]:
    p = adj_path()
    if not p.exists():
        return []
    rows, probs = AN._read_csv(p, ADJ_FIELDS)
    if probs:
        raise ValueError("; ".join(probs))
    return rows


def _summary(r: dict[str, str] | None) -> str:
    return "" if r is None else f"p{r['pdf_page']} {r['section']} {r['eligibility']} [{r['guide_entry_id'] or '-'}] {r['english_text'][:90]}"


def sha16(rows: list[dict[str, str]]) -> str:
    import hashlib

    return hashlib.sha256("\n".join("|".join(r[k] for k in AN.STATEMENT_FIELDS) for r in rows).encode("utf-8")).hexdigest()[:16]


def pairs_for(a_rows: list[dict[str, str]], b_rows: list[dict[str, str]] | None) -> list[AG.Pair]:
    return AG.align(a_rows, b_rows) if b_rows is not None else [(r, None) for r in a_rows]


def pending_items(label_id: str, a_rows: list[dict[str, str]], b_rows: list[dict[str, str]] | None) -> list[dict[str, str]]:
    double = b_rows is not None
    out = []
    for a, b in pairs_for(a_rows, b_rows):
        if AG.needs_adjudication(a, b, double):
            types = AG.issue_types(a, b) if double else []
            if any(x is not None and x["eligibility"] == "AMBIGUOUS" for x in (a, b)):
                types = sorted(set(types) | {"AMBIGUOUS"})
            out.append({"label_file_id": label_id, "row_ref_a": a["_n"] if a else "", "row_ref_b": b["_n"] if b else "", "issue_types": ";".join(types),
                        "a_summary": _summary(a), "b_summary": _summary(b)})
    return out


def sync_adjudication_sheet(items: list[dict[str, str]], a_hash: dict[str, str], b_hash: dict[str, str]) -> int:
    """Append sheet rows for new disagreements; never delete or alter a row a human has filled in. Returns rows added."""
    AN.GOLD.mkdir(parents=True, exist_ok=True)
    existing = read_adjudication()
    have = {(r["label_file_id"], r["row_ref_a"], r["row_ref_b"]) for r in existing}
    added = []
    for it in items:
        if (it["label_file_id"], it["row_ref_a"], it["row_ref_b"]) not in have:
            row = {k: "" for k in ADJ_FIELDS} | it
            row["a_rows_sha16"], row["b_rows_sha16"] = a_hash.get(it["label_file_id"], ""), b_hash.get(it["label_file_id"], "")
            added.append(row)
    if added or not adj_path().exists():
        with adj_path().open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, ADJ_FIELDS)
            w.writeheader()
            w.writerows([{k: r.get(k, "") for k in ADJ_FIELDS} for r in existing] + added)
    return len(added)


def validate_adjudication_row(r: dict[str, str]) -> list[str]:
    if not r["decision"]:
        return []
    errs = []
    if r["decision"] not in ADJ_DECISIONS:
        errs.append(f"decision must be one of {ADJ_DECISIONS}")
    if r["adjudicator_role"] not in ADJ_ROLES:
        errs.append(f"adjudicator_role must be one of {ADJ_ROLES}")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r["adjudicated_on"]):
        errs.append("adjudicated_on must be YYYY-MM-DD")
    if r["decision"] == "CUSTOM" and not r["final_eligibility"]:
        errs.append("CUSTOM needs final_eligibility (and the other final_* fields it changes)")
    if r["decision"] == "ACCEPT_B" and not r["row_ref_b"]:
        errs.append("ACCEPT_B needs a reviewer-B row")
    return errs


def _resolve(a: dict[str, str] | None, b: dict[str, str] | None, adj: dict[str, str]) -> dict[str, str] | None:
    """None means the statement is dropped (the chosen side did not record it)."""
    d = adj["decision"]
    chosen = a if d == "ACCEPT_A" else b if d == "ACCEPT_B" else (a or b)
    if chosen is None:
        return None
    out = dict(chosen)
    if d == "CUSTOM":
        for src, dst in (("final_eligibility", "eligibility"), ("final_section", "section"), ("final_guide_entry_id", "guide_entry_id"),
                         ("final_match_status", "match_status"), ("final_text", "english_text"), ("final_page", "pdf_page")):
            if adj[src]:
                out[dst] = adj[src]
        if out["eligibility"] != "ELIGIBLE" and not adj["final_match_status"]:
            out["match_status"] = "NOT_APPLICABLE"
            out["guide_entry_id"] = ""
    return out


def build_label_gold(label: dict[str, Any], a_rows: list[dict[str, str]], b_rows: list[dict[str, str]] | None,
                     adjudications: list[dict[str, str]], guide: AN.Guide) -> tuple[list[dict[str, Any]], list[str]]:
    """Return (gold rows, problems). Problems non-empty => no gold may be written for this label."""
    lid = label["labelFileId"]
    adj_by = {(r["row_ref_a"], r["row_ref_b"]): r for r in adjudications if r["label_file_id"] == lid}
    double = b_rows is not None
    problems: list[str] = []
    final: list[dict[str, str]] = []
    for a, b in pairs_for(a_rows, b_rows):
        ra, rb = (a["_n"] if a else ""), (b["_n"] if b else "")
        if AG.needs_adjudication(a, b, double):
            adj = adj_by.get((ra, rb))
            if adj is None or not adj["decision"]:
                problems.append(f"{lid}: unresolved disagreement/ambiguity (A row {ra or '-'}, B row {rb or '-'})")
                continue
            bad = validate_adjudication_row(adj)
            if bad:
                problems.append(f"{lid}: adjudication row (A {ra or '-'}, B {rb or '-'}): " + "; ".join(bad))
                continue
            row = _resolve(a, b, adj)
            adjudicated = True
        else:
            row, adjudicated = (dict(a) if a else None), False
        if row is None or row["eligibility"] == "INELIGIBLE":
            continue
        if row["eligibility"] == "AMBIGUOUS":
            problems.append(f"{lid}: A row {ra or '-'} still AMBIGUOUS after adjudication")
            continue
        row["_adjudicated"] = "1" if adjudicated else ""
        row["_a_n"] = ra
        final.append(row)
    # the resolved rows must satisfy the same rules as a reviewer's rows
    probe = [{**r, "_n": str(i), "reviewer_decision": "CONFIRMED"} for i, r in enumerate(final, 1)]
    for it in AN.validate_rows(probe, label["pages"], guide):
        problems.append(f"{lid}: final row {it['row']}: {it['code']}: {it['message']}")
    if problems:
        return [], problems
    by_a = {r["_a_n"]: i for i, r in enumerate(final, 1) if r["_a_n"]}
    out: list[dict[str, Any]] = []
    for i, r in enumerate(final, 1):
        t = r["english_text"]
        lh = r["list_header_row"]
        out.append({
            "goldId": f"{lid}:g{i:04d}", "labelFileId": lid, "labelRegNo": label["labelRegNo"], "labelVersion": label["acceptedDate"],
            "page": int(r["pdf_page"]), "section": r["section"], "route": r["route"] or None,
            "listHeaderGoldId": (f"{lid}:g{by_a[lh]:04d}" if lh in by_a else None),
            "text": t, "hasNegation": sum(neg_count(key(t)).values()) > 0, "numbers": numbers(t), "eligibility": "ELIGIBLE",
            "goldGuideEntryId": r["guide_entry_id"] or None, "goldMatchType": {"GUIDE_EXACT": "EXACT", "GUIDE_SPAN": "SPAN"}.get(r["match_status"]),
            "matchStatus": r["match_status"], "annotator": "A", "reviewer": "B" if double else None,
            "reviewerDecision": "ADJUDICATED" if r["_adjudicated"] else "CONFIRMED", "notes": r["notes"],
        })
    return out, []
