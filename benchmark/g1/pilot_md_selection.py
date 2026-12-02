"""PILOT-SELECTION.md writer."""

from __future__ import annotations

from typing import Any


def selection_md(sel: dict[str, Any], prep: list[str]) -> str:
    f, p = sel["filters"], sel["pages"]
    cands = ", ".join("`" + c + "`" for c in sel["candidatesAfterFilters"])
    L = [
        "# Pilot selection", "",
        "**This is a feasibility pilot, not a G1 benchmark.** The 20-label corpus, the 60% threshold and every other G1 criterion are unchanged.", "",
        "## Labels", "", "| Role | Label | Pages | Why |", "|---|---|---|---|",
        f"| Pilot 1 | `{sel['fixed'][0]}` (Warrior II) | {p[sel['fixed'][0]]} | named by the assignment |",
        f"| Pilot 2 | `{sel['fixed'][1]}` (Parazone 3SL) | {p[sel['fixed'][1]]} | named by the assignment; multi-column booklet |",
        f"| Pilot 3 | `{sel['third']}` | {p[sel['third']]} | selected by the rule below |", "",
        "## Rule for the third label (written before it was applied)", "",
        "Candidates are the 18 other frozen-corpus labels. A candidate is excluded if any of these hold:", "",
        f"1. Its **EPA registry signal word** (PPLS `signal_word`) is one a fixed label already uses ({', '.join(f['signalWordsExcluded'])}), so the pilot spans Danger, Warning and Caution.",
        "2. Its **registrant** equals a fixed label's registrant.",
        f"3. It has more than **{f['maxPages']} PDF pages**, to keep human effort bounded.", "",
        f"Remaining candidates: {cands}. The tie is broken by shuffling the sorted ids with `random.Random({sel['seed']})` and taking the first: **`{sel['third']}`**.", "",
        "The rule uses only EPA PPLS metadata, the registrant and the page count. It does not use parser output, matcher output or any coverage figure.",
        "The registry signal word is used on purpose instead of the parser-derived label signal word, which earlier proved unreliable.", "",
        "### Candidate table", "", "| Label | Registry signal | Registrant | Pages | Excluded because |", "|---|---|---|---|---|",
    ]
    for r in sel["table"]:
        why = "; ".join(r["excludedBecause"]) or "**eligible**"
        L.append(f"| `{r['labelFileId']}` | {r['registrySignalWord']} | {r['registrant']} | {r['pages']} | {why} |")
    L += ["", "## Independently annotated pilot label", "",
          f"Rule: {sel['independentRule']}. Result: **`{sel['independentLabel']}`** ({p[sel['independentLabel']]} pages).",
          "Warrior II and Parazone are also in the full-G1 reviewer-B selection, so they still need independent annotation later.", "",
          "## Annotation packages (the same ones the full G1 uses, so pilot work is not wasted)", "", *[f"- {m}" for m in prep], "",
          "All packages are **empty**. Annotators read the original PDFs and must not use parser output (`benchmark/g1/ANNOTATION-GUIDE.md`).", ""]
    return "\n".join(L) + "\n"
