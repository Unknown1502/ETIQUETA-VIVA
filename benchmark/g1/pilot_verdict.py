"""Rule-based reading of the pilot's machine measurements. Pure; no I/O. The rules are printed in PILOT-DECISION.md."""

from __future__ import annotations

from typing import Any

import pilot as P

SUPPORTIVE, INCONCLUSIVE = P.THRESHOLD, 0.50


def verdict(cov: dict[str, Any]) -> dict[str, Any]:
    mm = cov["machineMeasurements"]
    pooled_all, pooled_core = mm["pooledAllCoveredSections"], mm["pooledCoreSections"]
    per = mm["perLabel"]
    # G1 is a POOLED (micro) gate, so only pooled ceilings decide. B2 additionally assumes humans resolve every flagged guide pair.
    # (An earlier draft of this rule also let the best single label's core sections decide; a 59-statement subset reached 64% while the
    # pooled figure was far lower. That draft was discarded before any conclusion was written.)
    cand = {"pooled, all covered sections, ceiling B2": pooled_all["ceilings"]["B2_plusFlaggedPairsIfHumansResolveThem"],
            "pooled, core sections, ceiling B2": pooled_core["ceilings"]["B2_plusFlaggedPairsIfHumansResolveThem"]}
    known = {k: v for k, v in cand.items() if v is not None}
    if not known:
        return {"indicator": "INSUFFICIENT_DATA", "best": None, "bestScope": None, "candidates": cand}
    scope = max(known, key=lambda k: known[k])
    best = known[scope]
    ind = "SUPPORTIVE" if best >= SUPPORTIVE else "INCONCLUSIVE" if best >= INCONCLUSIVE else "NOT_SUPPORTIVE"
    core = pooled_core
    n = core["statements"] or 1
    b = core["byCategory"]
    seg_share = (b["STREAM_COVERED"] + core["exactButEngineRejects"]) / n
    gap_share = (b["PARTIAL"] + b["NEAR_VARIANT"] + b["RELATED"] + b["NO_COUNTERPART"]) / n
    main = "genuine guide coverage and wording" if gap_share > 2 * seg_share else "parsing and segmentation" if seg_share > 2 * gap_share else "a mix of parsing and guide coverage"
    return {"indicator": ind, "best": best, "bestScope": scope, "candidates": cand, "segmentationShareCore": seg_share, "guideGapShareCore": gap_share,
            "mainLimitation": main, "nearVariantShareCore": b["NEAR_VARIANT"] / n,
            "sensitivity": {"all": _sens(pooled_all), "core": _sens(pooled_core)}}


def _sens(s: dict[str, Any]) -> float | None:
    """NOT a valid G1 denominator: removes every statement with no guide counterpart, i.e. assumes ALL of them are swept-in non-safety text.
    The protocol counts product-specific safety statements, so this is only a bound that shows whether the result depends on swept-in text."""
    b = s["byCategory"]
    d = s["statements"] - b["NO_COUNTERPART"]
    return ((b["EXACT"] + b["STREAM_COVERED"] + b["EXACT_UNUSABLE_PAIR"]) / d) if d > 0 else None


def effort(sel: dict[str, Any], cov: dict[str, Any], full_covered: int | None, full_candidates: int) -> dict[str, Any]:
    per = cov["machineMeasurements"]["perLabel"]
    pilot_stmts = sum(p["overall"]["statements"] for p in per.values())
    ind = per[sel["independentLabel"]]["overall"]["statements"]
    lo, hi = P.STMT_PER_HOUR
    vm_lo, vm_hi = P.VERIFY_MIN_PER_ENTRY
    cands = cov["guideVerification"]["pilotCandidateEntries"]
    return {
        "assumptionsAreProposalsNotMeasurements": True, "statementsPerHour": [lo, hi], "verifyMinutesPerEntry": [vm_lo, vm_hi],
        "pilotAnnotationHours": [round(pilot_stmts / hi, 1), round(pilot_stmts / lo, 1)],
        "independentLabelHours": [round(ind / hi, 1), round(ind / lo, 1)],
        "pilotGuideVerificationHours": [round(cands * vm_lo / 60, 1), round(cands * vm_hi / 60, 1)],
        "fullAnnotationHoursEstimate": [round(full_covered / hi, 1), round(full_covered / lo, 1)] if full_covered else None,
        "fullGuideVerificationHours": [round(264 * vm_lo / 60, 1), round(264 * vm_hi / 60, 1)],
        "pilotStatementsParserEstimate": pilot_stmts,
    }
