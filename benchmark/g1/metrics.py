"""G1 metrics and decision rule (docs/16 §5, §8). Pure functions, no I/O.

The coverage denominator is the number of gold eligible statements, which a human identified from the PDF,
including statements the parser failed to extract. Parser output never changes the denominator.
"""

from __future__ import annotations

import random
from typing import Any

from ev_pipeline.match.normalize import key

MATCHED = ("MATCHED_EXACT", "MATCHED_EXACT_SPAN", "MATCHED_TEMPLATE")
THRESHOLD = 0.60
BOOTSTRAP_N = 10_000
SEED = 20261126
DANGER_WARNING = ("DANGER", "WARNING")


def _align(gold: list[dict[str, Any]], statements: list[dict[str, Any]]) -> dict[str, dict[str, Any] | None]:
    """Map each gold statement to an extracted statement with the same normalized text on the same page (each used once)."""
    pool: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for s in statements:
        pool.setdefault((int(s["page"]), key(s["raw_text"])), []).append(s)
    out: dict[str, dict[str, Any] | None] = {}
    for g in gold:
        cands = pool.get((int(g["page"]), key(g["text"])), [])
        out[g["goldId"]] = cands.pop(0) if cands else None
    return out


def label_metrics(
    gold: list[dict[str, Any]],
    statements: list[dict[str, Any]],
    results: list[dict[str, Any]],
    es_sha_by_entry: dict[str, str],
) -> dict[str, Any]:
    align = _align(gold, statements)
    by_stmt: dict[str, dict[str, Any]] = {}
    for r in results:
        for sid in r["statementIds"]:
            by_stmt[sid] = r
    n = len(gold)
    recovered = sum(1 for g in gold if align[g["goldId"]] is not None)
    matched_ok = 0
    ceiling = sum(1 for g in gold if g.get("goldGuideEntryId"))
    gold_matched_result_ids: set[tuple[str, ...]] = set()
    per_gold: dict[str, bool] = {}
    for g in gold:
        per_gold[g["goldId"]] = False
        s = align[g["goldId"]]
        if s is None:
            continue
        r = by_stmt.get(s["statement_id"])
        if r and r["status"] in MATCHED and g.get("goldGuideEntryId"):
            if g["goldGuideEntryId"] in r["entryRefs"] and r["esSha256"] == es_sha_by_entry.get(g["goldGuideEntryId"]):
                matched_ok += 1
                per_gold[g["goldId"]] = True
                gold_matched_result_ids.add(tuple(r["statementIds"]))
    accepted = [r for r in results if r["status"] in MATCHED]
    correct_accepted = sum(1 for r in accepted if tuple(r["statementIds"]) in gold_matched_result_ids)
    return {
        "goldEligible": n,
        "extractionRecovered": recovered,
        "ceilingCount": ceiling,
        "matchedCorrect": matched_ok,
        "accepted": len(accepted),
        "acceptedCorrect": correct_accepted,
        "perGold": per_gold,
    }


def bootstrap_ci(per_label: list[tuple[int, int]], n_resamples: int = BOOTSTRAP_N, seed: int = SEED) -> tuple[float, float] | None:
    """Label-level bootstrap of micro-averaged coverage. per_label = [(matched, eligible)]. Reported, never used to decide."""
    pl = [x for x in per_label if x[1] > 0]
    if not pl:
        return None
    rng = random.Random(seed)
    vals: list[float] = []
    k = len(pl)
    for _ in range(n_resamples):
        m = e = 0
        for _ in range(k):
            a, b = pl[rng.randrange(k)]
            m += a
            e += b
        vals.append(m / e if e else 0.0)
    vals.sort()
    return vals[int(0.025 * n_resamples)], vals[int(0.975 * n_resamples) - 1]


def decide(
    coverage: float | None,
    critical_errors: int,
    negation_errors: int,
    template_errors: int,
    audit_complete: bool,
    gold_complete: bool,
    gold_review_complete: bool,
) -> tuple[str, list[str]]:
    """docs/16 §8, with template errors treated as critical (user requirement: zero invalid template substitutions)."""
    reasons: list[str] = []
    if critical_errors > 0 or negation_errors > 0 or template_errors > 0:
        reasons.append(f"safety: criticalErrors={critical_errors} negationErrors={negation_errors} templateErrors={template_errors}")
        return "NO_GO", reasons
    if not gold_complete:
        reasons.append("gold annotations missing for one or more corpus labels")
    if not gold_review_complete:
        reasons.append("gold second-reviewer pass / agreement not recorded")
    if not audit_complete:
        reasons.append("human audit of accepted matches incomplete")
    if reasons:
        return "INCOMPLETE", reasons
    assert coverage is not None
    if coverage >= THRESHOLD:
        return "PASS", [f"coverage {coverage:.4f} >= {THRESHOLD}"]
    return "NO_GO", [f"coverage {coverage:.4f} < {THRESHOLD}"]


def aggregate(
    per_label: dict[str, dict[str, Any]],
    labels_meta: dict[str, dict[str, Any]],
    audit: dict[tuple[str, str], dict[str, Any]],
    accepted_ids: dict[str, list[tuple[str, ...]]],
    gold_labels_present: set[str],
    all_labels: set[str],
    gold_review_complete: bool,
) -> dict[str, Any]:
    total = sum(m["goldEligible"] for m in per_label.values())
    matched = sum(m["matchedCorrect"] for m in per_label.values())
    ceiling = sum(m["ceilingCount"] for m in per_label.values())
    recovered = sum(m["extractionRecovered"] for m in per_label.values())
    accepted = sum(m["accepted"] for m in per_label.values())
    accepted_ok = sum(m["acceptedCorrect"] for m in per_label.values())
    audited = {k: v for k, v in audit.items()}
    need = {(lab, ids[0]) for lab, lst in accepted_ids.items() for ids in lst}
    # Every accepted match needs a human verdict. With zero accepted matches there is nothing to audit (vacuously complete).
    audit_complete = need <= set(audited)
    crit = [v for k, v in audited.items() if k in need and str(v.get("verdict", "")).startswith("CRITICAL_ERROR")]
    neg = [v for v in crit if v.get("reason") == "negation"]
    tpl = [v for v in crit if v.get("reason") == "template slot"]
    numunit = [v for v in crit if v.get("reason") == "number/unit"]
    coverage = (matched / total) if total else None
    macro_list = [m["matchedCorrect"] / m["goldEligible"] for m in per_label.values() if m["goldEligible"]]
    macro = (sum(macro_list) / len(macro_list)) if macro_list else None
    dw = {lab for lab, m in labels_meta.items() if m.get("signalWordOnLabel") in DANGER_WARNING}
    dw_total = sum(per_label[l]["goldEligible"] for l in dw if l in per_label)
    dw_matched = sum(per_label[l]["matchedCorrect"] for l in dw if l in per_label)
    gold_complete = all_labels <= gold_labels_present
    decision, reasons = decide(coverage, len(crit), len(neg), len(tpl), audit_complete, gold_complete, gold_review_complete)
    ci = bootstrap_ci([(m["matchedCorrect"], m["goldEligible"]) for m in per_label.values()])
    return {
        "decision": decision,
        "decisionReasons": reasons,
        "metrics": {
            "goldEligible": total,
            "extractionRecall": (recovered / total) if total else None,
            "coverage": coverage,
            "macroCoverage": macro,
            "attainableCeiling": (ceiling / total) if total else None,
            "precision": (accepted_ok / accepted) if accepted else None,
            "acceptedMatches": accepted,
            "criticalErrors": len(crit),
            "negationErrors": len(neg),
            "templateErrors": len(tpl),
            "numberUnitErrors": len(numunit),
            "dangerWarningCoverage": (dw_matched / dw_total) if dw_total else None,
        },
        "auditComplete": audit_complete,
        "goldComplete": gold_complete,
        "goldReviewComplete": gold_review_complete,
        "ci95": ({"coverageLow": ci[0], "coverageHigh": ci[1], "method": f"label bootstrap, {BOOTSTRAP_N} resamples, seed {SEED}"} if ci else None),
    }


def not_computable(accepted: int, reasons: list[str]) -> dict[str, Any]:
    """Result block used when required human work is incomplete. No coverage-derived value is produced, not even 0."""
    return {
        "decision": "INCOMPLETE",
        "decisionReasons": ["coverage is NOT COMPUTABLE: required human annotation/verification is incomplete", *reasons],
        "metrics": {
            "goldEligible": 0, "extractionRecall": None, "coverage": None, "macroCoverage": None, "attainableCeiling": None, "precision": None,
            "acceptedMatches": accepted, "criticalErrors": 0, "negationErrors": 0, "templateErrors": 0, "numberUnitErrors": 0,
            "dangerWarningCoverage": None,
        },
        "auditComplete": accepted == 0,
        "goldComplete": False,
        "goldReviewComplete": False,
        "ci95": None,
    }
