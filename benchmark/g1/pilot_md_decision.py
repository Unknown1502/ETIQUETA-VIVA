"""PILOT-DECISION.md writer."""

from __future__ import annotations

from typing import Any

import pilot as P
import pilot_verdict as V
from pilot_md_tables import pct

ACTION = {
    "NOT_SUPPORTIVE": "**Do not start the full 20-label annotation as currently scoped.** Even the most generous deterministic ceiling is below 60%. "
                      "A product decision (docs/16 §9, stage-7 fallback) is needed before spending human time. If you want human confirmation first, annotate only the smallest label.",
    "INCONCLUSIVE": "**Run the human pilot before committing to the full annotation.** The machine ceiling is close enough to 60% that parser denominators could change the answer.",
    "SUPPORTIVE": "**A deterministic path to 60% is not ruled out. Run the human pilot, then decide.** The machine ceiling is not a G1 result.",
    "INSUFFICIENT_DATA": "No machine ceiling could be computed.",
}


def decision_md(cov: dict[str, Any], sel: dict[str, Any], v: dict[str, Any], e: dict[str, Any]) -> str:
    hd = cov["humanDependent"]
    L = ["# Pilot decision", "",
         "**This is the decision for the feasibility pilot only. It is not a G1 result.** G1 is unchanged: 20 labels, >= 60% coverage, zero critical negation errors, zero false accepted translations, zero invalid template substitutions, complete provenance, independent verification.", "",
         f"## Status of the evidence", "",
         f"- Machine measurements (segmentation-independent analysis of the 3 frozen PDFs): **available**.",
         f"- Human gold, independent review, guide verification and audit: **{hd['status']}**. " + ("; ".join(hd["reasons"][:4]) if hd["reasons"] else ""),
         f"- Guide entries verified by a person: {cov['guideVerification']['verified']} of {cov['guideVerification']['entriesTotal']}.", "",
         "## Reading rules (fixed before looking at the numbers)", "",
         f"1. G1 is a pooled (micro) gate, so only POOLED ceilings decide: take the more generous of pooled-all-sections and pooled-core-sections ceiling B2 "
         "(exact matches, plus statements wholly covered by guide phrases once boundaries are ignored, plus flagged guide pairs that humans resolve). Single-label figures are shown but never decide.",
         f"2. >= {pct(V.SUPPORTIVE)} is SUPPORTIVE. {pct(V.INCONCLUSIVE)} to {pct(V.SUPPORTIVE)} is INCONCLUSIVE. Below {pct(V.INCONCLUSIVE)} is NOT SUPPORTIVE.",
         "3. Near-variant wording (ceiling C) is never counted: matching it needs fuzzy matching or generated Spanish, both forbidden.", "",
         "## Machine indicator", "", f"**{v['indicator'].replace('_', ' ')}.** Most generous pooled ceiling = **{pct(v['best'])}** ({v['bestScope']}).", "",
         "| Scope | Ceiling used |", "|---|---|", *[f"| {k} | {pct(x)} |" for k, x in v["candidates"].items()], ""]
    if v["best"] is not None:
        L += ["## Is the limitation parsing or the guide?", "",
              f"In the core sections, segmentation-fixable statements are {pct(v['segmentationShareCore'])} of statements; statements with only a wording variant, a loose relation or no counterpart are {pct(v['guideGapShareCore'])} "
              f"(near variants alone {pct(v['nearVariantShareCore'])}). The main limitation is **{v['mainLimitation']}**.", "",
              "Caveats that cut both ways: the denominators are parser statements. Parser misses are not counted (that would LOWER coverage); "
              "non-safety text swept into a section inflates the count (that would raise coverage if removed). A human pilot replaces them with a true denominator.", "",
              "### Does the conclusion depend on swept-in non-safety text?", "",
              f"Bound, not a valid G1 denominator: remove every statement that has no counterpart in the guide, which wrongly treats all product-specific safety statements as ineligible. "
              f"Result: pooled core {pct(v['sensitivity']['core'])}, pooled all sections {pct(v['sensitivity']['all'])}. "
              + ("This impossible best case stays below 60%, so the conclusion does not depend on swept-in text. "
                 + ("It comes within 5 points of 60%, so the margin is thin: a true denominator that drops many non-safety statements AND keeps few real gaps would be needed to change the answer, "
                    "and the pilot's own sample shows many NO_COUNTERPART statements are genuine safety text." if any(x is not None and x >= P.THRESHOLD - 0.05 for x in v['sensitivity'].values()) else "")
                 if all(x is not None and x < P.THRESHOLD for x in v['sensitivity'].values())
                 else "This bound reaches 60%, so the conclusion IS sensitive to the denominator and only the human pilot can settle it."), ""]
    L += ["## Can it be improved without fuzzy matching or generated translations?", "",
          f"- Segmentation and extraction fixes can add at most the gap between ceilings A and B (the table in PILOT-ERROR-ANALYSIS.md shows both per label). Core sections: segmentation-fixable share is {pct(v.get('segmentationShareCore'))}. Accepted matches can never exceed ceiling B.",
          "- Verified templates cover only the single template candidate in the guide, and none is verified.",
          "- Wording variants and product-specific sentences cannot be matched deterministically. They would need the guide to grow, registrants to adopt guide wording, or human translation, all outside this project's rules.", "",
          "## Remaining human effort (proposed rates, not measurements)", "",
          f"- Pilot annotation: {e['pilotAnnotationHours'][0]}-{e['pilotAnnotationHours'][1]} h for about {e['pilotStatementsParserEstimate']} statements (parser estimate), plus {e['independentLabelHours'][0]}-{e['independentLabelHours'][1]} h for the independent label.",
          f"- Pilot guide verification: {cov['guideVerification']['pilotCandidateEntries']} candidate entries, {e['pilotGuideVerificationHours'][0]}-{e['pilotGuideVerificationHours'][1]} h.",
          *([f"- Full G1 annotation: {e['fullAnnotationHoursEstimate'][0]}-{e['fullAnnotationHoursEstimate'][1]} h plus {e['fullGuideVerificationHours'][0]}-{e['fullGuideVerificationHours'][1]} h of guide verification, "
             "using the parser's covered-section statement count. docs/16 budgets 10-15 h assuming about 1,000 statements; the parser counts several times that, partly swept-in non-safety text. The true figure lies between."] if e["fullAnnotationHoursEstimate"] else []), "",
          "## Recommendation", "", ACTION[v["indicator"]], "",
          "No GO is recorded. The full G1 stays INCOMPLETE and its criteria are unchanged.", ""]
    return "\n".join(L) + "\n"
