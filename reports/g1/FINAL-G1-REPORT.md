# FINAL G1 report

## Decision: **INCOMPLETE**

- coverage is NOT COMPUTABLE: required human annotation/verification is incomplete
- a-submitted: PENDING (0 of 20 submitted ({'NOT_STARTED': 20}))
- page-status: PENDING (0 of 646 pages have a status)
- rows-valid: PENDING (0 row(s) by reviewer A across 0 submitted label(s); 0 error(s); nothing to evaluate yet)
- signal-words: PENDING (0 of 20 labels have a human-recorded signal word; 0 are DANGER/WARNING so far)
- adjudication: PENDING (0 unresolved item(s); 0 adjudication row(s) on file; not evaluable until every label is submitted)
- gold-files: PENDING (0 of 20 gold files present and consistent)
- guide-verified: PENDING (no guide entries are referenced yet; gold is not complete for every label, so this cannot be judged final)
- reviewer-b: PENDING (agreement NOT_COMPUTABLE)
- attestations: PENDING (0 submission(s) on file; 0 without attestation)

This report states only what was measured or recorded. Every item that needs a person is marked PENDING.

## Required conditions

| Condition | Status |
|---|---|
| 20 real EPA labels, frozen corpus intact | PASS |
| At least 10 DANGER/WARNING labels (human-recorded) | PENDING (0 recorded so far) |
| Gold annotation of all 20 labels, pages and statements | PENDING (0 of 20 labels have gold) |
| Independent reviewer B and agreement | PENDING |
| Adjudication of disagreements | PENDING |
| Guide entries relied on are human-verified | PENDING; 0 of 264 entries verified |
| Human audit of every accepted match | not applicable: no match was accepted, so nothing exists to audit (accepted matches: 0) |
| Coverage >= 60%, 0 critical/negation/number-unit/template errors | NOT COMPUTABLE |

## Metrics (denominator = every human-identified eligible statement, including parser misses)

| Metric | Value |
|---|---|
| Gold eligible statements | NOT COMPUTABLE |
| Extraction recall | NOT COMPUTABLE |
| Matching coverage, micro (gate) | NOT COMPUTABLE |
| Matching coverage, macro (mean of per-label) | NOT COMPUTABLE |
| Attainable ceiling | NOT COMPUTABLE |
| Accepted-match precision | NOT COMPUTABLE |
| Danger/Warning subset coverage | NOT COMPUTABLE |
| Accepted matches | 0 |
| Critical errors | 0 (0 because no match was accepted: this is not evidence of safety) |
| Negation errors | 0 (0 because no match was accepted: this is not evidence of safety) |
| Number/unit errors | 0 (0 because no match was accepted: this is not evidence of safety) |
| Template errors | 0 (0 because no match was accepted: this is not evidence of safety) |
| 95% CI (label bootstrap, reported only) | NOT COMPUTABLE |

## Unmatched statement counts (strict matching, all 20 labels, parser statements)

| Status | Statements |
|---|---|
| OUT_OF_GUIDE_SCOPE | 1397 |
| UNMATCHED_NO_ENTRY | 3399 |

## Preliminary automated diagnostic (NOT a gate result)

No human gold exists unless annotation is complete, so these use the parser's own statement list as the denominator.
They cannot count statements the parser failed to extract, which the gate requires.

- Statements the segmenter placed in guide-covered sections: 3399
- Statements that would exactly match an *unverified* guide entry if it were verified (hypothetical, no Spanish emitted): 420 (12.4%)
- Strict matching (verified entries only) accepts: 0
- Caveat: the segmented count can include text swept into a covered section, and it excludes parser misses and flagged guide pairs.

| Section | Segmented | Hypothetical match | Share |
|---|---|---|---|
| ENV | 201 | 4 | 2.0% |
| FIRST_AID | 640 | 156 | 24.4% |
| KOOROC | 24 | 24 | 100.0% |
| PHYSCHEM | 70 | 4 | 5.7% |
| PPE | 577 | 110 | 19.1% |
| PRECAUTIONARY | 232 | 54 | 23.3% |
| RUP | 50 | 0 | 0.0% |
| SIGNAL | 39 | 20 | 51.3% |
| STORAGE | 1566 | 48 | 3.1% |

## Per label (gold-based)

_NOT COMPUTABLE: gold annotation is incomplete._

## Per section (gold-based)

_NOT COMPUTABLE._

## Safety statement

No claim about translation safety is made. No translation was accepted, so no safety property was exercised on label data. The corpus-wide negation, number and ambiguity tests in `pipeline/tests` exercise the matcher logic on the guide text with entries treated as verified in memory only; they are not evidence about accepted output.

Run `da9c27e42cdced80`, engine 0.1.0, guide corpus 0.1.0-needs-manual. Re-run: `python benchmark/g1/run.py` (offline).
