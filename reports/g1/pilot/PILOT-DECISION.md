# Pilot decision

**This is the decision for the feasibility pilot only. It is not a G1 result.** G1 is unchanged: 20 labels, >= 60% coverage, zero critical negation errors, zero false accepted translations, zero invalid template substitutions, complete provenance, independent verification.

## Status of the evidence

- Machine measurements (segmentation-independent analysis of the 3 frozen PDFs): **available**.
- Human gold, independent review, guide verification and audit: **PENDING**. reviewer A has not submitted 000100-01295-20250703 (status NOT_STARTED); reviewer A has not submitted 089432-00001-20250821 (status NOT_STARTED); reviewer A has not submitted 042750-00157-20250303 (status NOT_STARTED); independent reviewer B has not submitted 042750-00157-20250303 (status NOT_STARTED)
- Guide entries verified by a person: 0 of 264.

## Reading rules (fixed before looking at the numbers)

1. G1 is a pooled (micro) gate, so only POOLED ceilings decide: take the more generous of pooled-all-sections and pooled-core-sections ceiling B2 (exact matches, plus statements wholly covered by guide phrases once boundaries are ignored, plus flagged guide pairs that humans resolve). Single-label figures are shown but never decide.
2. >= 60.0% is SUPPORTIVE. 50.0% to 60.0% is INCONCLUSIVE. Below 50.0% is NOT SUPPORTIVE.
3. Near-variant wording (ceiling C) is never counted: matching it needs fuzzy matching or generated Spanish, both forbidden.

## Machine indicator

**NOT SUPPORTIVE.** Most generous pooled ceiling = **30.0%** (pooled, core sections, ceiling B2).

| Scope | Ceiling used |
|---|---|
| pooled, all covered sections, ceiling B2 | 21.2% |
| pooled, core sections, ceiling B2 | 30.0% |

## Is the limitation parsing or the guide?

In the core sections, segmentation-fixable statements are 4.2% of statements; statements with only a wording variant, a loose relation or no counterpart are 70.0% (near variants alone 7.0%). The main limitation is **genuine guide coverage and wording**.

Caveats that cut both ways: the denominators are parser statements. Parser misses are not counted (that would LOWER coverage); non-safety text swept into a section inflates the count (that would raise coverage if removed). A human pilot replaces them with a true denominator.

### Does the conclusion depend on swept-in non-safety text?

Bound, not a valid G1 denominator: remove every statement that has no counterpart in the guide, which wrongly treats all product-specific safety statements as ineligible. Result: pooled core 58.2%, pooled all sections 50.6%. This impossible best case stays below 60%, so the conclusion does not depend on swept-in text. It comes within 5 points of 60%, so the margin is thin: a true denominator that drops many non-safety statements AND keeps few real gaps would be needed to change the answer, and the pilot's own sample shows many NO_COUNTERPART statements are genuine safety text.

## Can it be improved without fuzzy matching or generated translations?

- Segmentation and extraction fixes can add at most the gap between ceilings A and B (the table in PILOT-ERROR-ANALYSIS.md shows both per label). Core sections: segmentation-fixable share is 4.2%. Accepted matches can never exceed ceiling B.
- Verified templates cover only the single template candidate in the guide, and none is verified.
- Wording variants and product-specific sentences cannot be matched deterministically. They would need the guide to grow, registrants to adopt guide wording, or human translation, all outside this project's rules.

## Remaining human effort (proposed rates, not measurements)

- Pilot annotation: 4.0-5.8 h for about 405 statements (parser estimate), plus 0.8-1.1 h for the independent label.
- Pilot guide verification: 54 candidate entries, 0.9-1.8 h.
- Full G1 annotation: 34.0-48.6 h plus 4.4-8.8 h of guide verification, using the parser's covered-section statement count. docs/16 budgets 10-15 h assuming about 1,000 statements; the parser counts several times that, partly swept-in non-safety text. The true figure lies between.

## Recommendation

**Do not start the full 20-label annotation as currently scoped.** Even the most generous deterministic ceiling is below 60%. A product decision (docs/16 §9, stage-7 fallback) is needed before spending human time. If you want human confirmation first, annotate only the smallest label.

No GO is recorded. The full G1 stays INCOMPLETE and its criteria are unchanged.

