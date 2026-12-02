"""Inter-annotator agreement (docs/16 §4). Pure functions over submitted statement rows; no I/O.

Rows are dicts as read from statements.csv (strings). Alignment is by (page, normalized text), so two reviewers who split
the same sentence differently show up as a *boundary* disagreement, which is the point of measuring it.
"""

from __future__ import annotations

import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "pipeline"))
from ev_pipeline.match.normalize import key  # noqa: E402

Row = dict[str, str]
Pair = tuple["Row | None", "Row | None"]


def align(a_rows: list[Row], b_rows: list[Row]) -> list[Pair]:
    """Deterministic alignment. Pass 1: same page and same normalized text. Pass 2: same text, pages one apart (a statement
    that runs across a page break). Unmatched A rows stay in A order; unmatched B rows follow in B order."""
    b_used = [False] * len(b_rows)
    by_pk: dict[tuple[str, str], list[int]] = defaultdict(list)
    by_k: dict[str, list[int]] = defaultdict(list)
    for j, b in enumerate(b_rows):
        by_pk[(b["pdf_page"], key(b["english_text"]))].append(j)
        by_k[key(b["english_text"])].append(j)
    match_a: dict[int, int] = {}
    for i, a in enumerate(a_rows):
        c = [j for j in by_pk.get((a["pdf_page"], key(a["english_text"])), []) if not b_used[j]]
        if c:
            match_a[i] = c[0]
            b_used[c[0]] = True
    for i, a in enumerate(a_rows):
        if i in match_a or not a["pdf_page"].isdigit():
            continue
        c = [j for j in by_k.get(key(a["english_text"]), []) if not b_used[j] and b_rows[j]["pdf_page"].isdigit() and abs(int(b_rows[j]["pdf_page"]) - int(a["pdf_page"])) == 1]
        if c:
            match_a[i] = c[0]
            b_used[c[0]] = True
    pairs: list[Pair] = [(a, b_rows[match_a[i]] if i in match_a else None) for i, a in enumerate(a_rows)]
    pairs += [(None, b) for j, b in enumerate(b_rows) if not b_used[j]]
    return pairs


def issue_types(a: Row | None, b: Row | None) -> list[str]:
    if a is None or b is None:
        return ["BOUNDARY"]
    out = []
    if a["pdf_page"] != b["pdf_page"]:
        out.append("PAGE")
    if a["eligibility"] != b["eligibility"]:
        out.append("ELIGIBILITY")
    if a["section"] != b["section"]:
        out.append("SECTION")
    if a["guide_entry_id"] != b["guide_entry_id"]:
        out.append("GUIDE_MATCH")
    return out


def needs_adjudication(a: Row | None, b: Row | None, double: bool) -> bool:
    present = [x for x in (a, b) if x is not None]
    if not present or all(x["eligibility"] == "INELIGIBLE" for x in present):
        return False
    if any(x["eligibility"] == "AMBIGUOUS" for x in present):
        return True
    if not double:
        return False
    if a is None or b is None:
        return True
    return bool(issue_types(a, b))


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    """Cohen's kappa for two raters over nominal categories. None when undefined (no items, or chance agreement = 1)."""
    n = len(pairs)
    if n == 0:
        return None
    po = sum(1 for x, y in pairs if x == y) / n
    ca, cb = Counter(x for x, _ in pairs), Counter(y for _, y in pairs)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in set(ca) | set(cb))
    if pe >= 1.0:
        return None
    return (po - pe) / (1 - pe)


def _raw(pairs: list[tuple[str, str]]) -> float | None:
    return (sum(1 for x, y in pairs if x == y) / len(pairs)) if pairs else None


def compare_label(a_rows: list[Row], b_rows: list[Row]) -> dict[str, Any]:
    pairs = align(a_rows, b_rows)
    pop = [(a, b) for a, b in pairs if any(x is not None and x["eligibility"] in ("ELIGIBLE", "AMBIGUOUS") for x in (a, b))]
    both = [(a, b) for a, b in pop if a is not None and b is not None]
    only_a = sum(1 for a, b in pop if b is None)
    only_b = sum(1 for a, b in pop if a is None)
    elig = [(a["eligibility"], b["eligibility"]) for a, b in both]
    sect = [(a["section"], b["section"]) for a, b in both]
    both_e = [(a, b) for a, b in both if a["eligibility"] == b["eligibility"] == "ELIGIBLE"]
    entry = [(a["guide_entry_id"] or "NONE", b["guide_entry_id"] or "NONE") for a, b in both_e]
    has = [("YES" if a["guide_entry_id"] else "NO", "YES" if b["guide_entry_id"] else "NO") for a, b in both_e]
    m = len(both)
    return {
        "pairsInPopulation": len(pop), "matched": m, "onlyA": only_a, "onlyB": only_b,
        "boundary": {"jaccard": (m / len(pop)) if pop else None, "dice": (2 * m / (2 * m + only_a + only_b)) if pop else None},
        "eligibility": {"n": len(elig), "raw": _raw(elig), "kappa": kappa(elig), "pairs": elig},
        "section": {"n": len(sect), "raw": _raw(sect), "kappa": kappa(sect), "pairs": sect},
        "guideEntry": {"n": len(entry), "raw": _raw(entry), "kappa": kappa(entry), "pairs": entry},
        "hasEquivalent": {"n": len(has), "raw": _raw(has), "kappa": kappa(has), "pairs": has},
        "needAdjudication": sum(1 for a, b in pairs if needs_adjudication(a, b, True)),
        "aEligible": sum(1 for a in a_rows if a["eligibility"] == "ELIGIBLE"),
    }


def pool(per_label: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Micro-pool the per-label comparisons (pairs concatenated), so kappa is computed over all double-annotated statements."""
    def cat(name: str) -> list[tuple[str, str]]:
        return [p for r in per_label.values() for p in r[name]["pairs"]]

    m = sum(r["matched"] for r in per_label.values())
    oa = sum(r["onlyA"] for r in per_label.values())
    ob = sum(r["onlyB"] for r in per_label.values())
    popn = sum(r["pairsInPopulation"] for r in per_label.values())

    def blk(name: str) -> dict[str, Any]:
        p = cat(name)
        return {"n": len(p), "rawAgreement": _raw(p), "cohenKappa": kappa(p)}

    return {
        "boundary": {"matched": m, "onlyA": oa, "onlyB": ob, "population": popn, "jaccard": (m / popn) if popn else None,
                     "dice": (2 * m / (2 * m + oa + ob)) if popn else None},
        "eligibility": blk("eligibility"), "section": blk("section"), "guideEntry": blk("guideEntry"), "hasEquivalent": blk("hasEquivalent"),
    }
