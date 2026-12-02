"""PILOT-ERROR-ANALYSIS.md writer. English text only; no Spanish is produced or shown."""

from __future__ import annotations

from typing import Any

import pilot as P
from pilot_md_tables import cat_table, ceiling_table, pct, scopes

MEANING = [
    ("EXACT", "statement words equal a guide phrase that has a clean pair (case, quotes, punctuation ignored)", "none: matchable once the pair is verified"),
    ("EXACT_UNUSABLE_PAIR", "equal to a guide phrase whose English/Spanish pairing is flagged", "guide extraction: a human must resolve the pair"),
    ("STREAM_COVERED", "not equal to one phrase, but every word lies inside exact guide phrases once statement boundaries are ignored", "segmentation: a better segmenter or span rule could match it"),
    ("PARTIAL", "part of the statement lies inside exact guide phrases, the rest does not", "the label says more than the guide does"),
    ("NEAR_VARIANT", "Jaccard >= 0.70 to the closest guide phrase, different wording", "wording: needs fuzzy matching or a human (forbidden)"),
    ("RELATED", "Jaccard 0.40-0.70", "wording or different content"),
    ("NO_COUNTERPART", "Jaccard < 0.40", "genuine absence from the guide (product-specific text)"),
]


def examples(probes: dict[str, dict[str, Any]], entries: dict[str, dict[str, Any]], cat: str, n: int = 4, usable_only: bool = False) -> list[str]:
    out = []
    for lid, p in probes.items():
        rows = [r for r in p["rows"] if r["category"] == cat and (not usable_only or (r["usable"] and not r["engineHypothetical"]))]
        for r in rows[:n]:
            g = f" | nearest guide English `{r['entries'][0]}`: {entries[r['entries'][0]]['en'][:110]}" if r["entries"] and cat in ("NEAR_VARIANT", "RELATED") else ""
            out.append(f"- `{lid}` p{r['page']} [{r['section']}] j={r['jaccard']}: {r['text'][:130]}{g}")
    return out


def error_md(cov: dict[str, Any], probes: dict[str, dict[str, Any]], entries: list[dict[str, Any]]) -> str:
    by = {e["entryId"]: e for e in entries}
    L = ["# Pilot error analysis (machine measurements)", "",
         "**Provenance.** Computed from the frozen PDFs and the extracted guide English with **no human gold**. The unit is the PARSER's statement inside a guide-covered section.",
         "Parser misses are therefore NOT in these denominators, swept-in non-safety text may inflate them, and nothing here is a G1 value.", "",
         "## Categories", "", "| Category | Meaning | Failure is mostly |", "|---|---|---|", *[f"| {a} | {b} | {c} |" for a, b, c in MEANING], "",
         "## Statements by category", "", *cat_table(scopes(cov, probes)), "",
         f"Core sections = {', '.join(P.CORE_SECTIONS)} (least exposed to non-safety text being swept into a section).", "",
         "## Ceilings (share of statements)", "", *ceiling_table(scopes(cov, probes)), "",
         "Ceiling A counts statements equal to a guide phrase with a clean pair. B adds statements wholly covered by guide phrases once boundaries are ignored. "
         "B2 also assumes humans resolve every flagged guide pair. C adds near-variant wording and is shown only to show what would NOT be allowed.", ""]
    L += ["## Extraction sanity", "", "| Label | Pages | Words extracted | Long merged tokens (>=18 letters) | x-tolerance by page |", "|---|---|---|---|---|"]
    for lid, p in probes.items():
        e = p["extraction"]
        L.append(f"| `{lid}` | {p['pages']} | {e['wordsExtracted']} | {e['longMergedTokens']} | {e['xToleranceByPage']} |")
    L += ["", "## Where exact matches exist but the engine still would not match", ""]
    n = sum(p["overall"]["exactButEngineRejects"] for p in probes.values())
    L += [f"{n} statement(s) have a guide phrase with equal words and a usable pair, but the engine (which keeps punctuation and checks guards) rejects them if verified.", *examples(probes, by, "EXACT", usable_only=True), ""]
    for cat, title in (("STREAM_COVERED", "Covered by guide phrases only when statement boundaries are ignored (segmentation-attributable)"),
                       ("PARTIAL", "Partly covered: the label says more than the guide does"),
                       ("NEAR_VARIANT", "Wording variants of a guide phrase (not matchable without fuzzy matching)"),
                       ("NO_COUNTERPART", "No guide phrase at all (genuine coverage gap)")):
        L += [f"## {title}", "", *(examples(probes, by, cat) or ["- none"]), ""]
    L += ["## By section (all 3 labels pooled)", "", "| Section | Statements | EXACT | NEAR_VARIANT | NO_COUNTERPART |", "|---|---|---|---|---|"]
    secs = sorted({s for p in probes.values() for s in p["bySection"]})
    for s in secs:
        rows = [r for p in probes.values() for r in p["rows"] if r["section"] == s]
        c = lambda k: sum(1 for r in rows if r["category"] == k)  # noqa: E731
        L.append(f"| {s} | {len(rows)} | {c('EXACT')} | {c('NEAR_VARIANT')} | {c('NO_COUNTERPART')} |")
    return "\n".join(L) + "\n"
