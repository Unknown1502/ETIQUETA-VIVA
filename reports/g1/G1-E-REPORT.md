# G1-E: Final Reproducible Benchmark Execution Report

**Final gate decision: INCOMPLETE**  
**G1-E was not started automatically.** G1-E is now complete. Stopping.

---

## 1. Baseline reproduction

The official G1 benchmark was executed via `python benchmark/g1/run.py` (offline, no EPA API access).  
The seg-v2 implementation diagnostic was independently re-run via `python benchmark/g1/implementation.py seg-v2 reports/g1/implementation/seg-v2-e`.  
Both produced **byte-identical outputs** to their archived predecessors. No input was modified.

| Run | Command | Exit code | Output |
|---|---|---|---|
| Validator | `python benchmark/g1/validate.py` | 0 | ANNOTATION INCOMPLETE |
| Official gate | `python benchmark/g1/run.py` | 0 | decision=INCOMPLETE |
| Seg-v2 re-run | `python benchmark/g1/implementation.py seg-v2 reports/g1/implementation/seg-v2-e` | 0 | gate=INCOMPLETE |
| Safety tests | `pytest test_g1c_safety.py test_matcher.py test_negation_corpus.py ...` | 0 | 176 passed, 1 skipped |
| Full suite | `pytest pipeline/tests` | 0 | **886 passed, 1 skipped** |

---

## 2. Final statement classification

All numbers verified against `reports/g1/implementation/seg-v2-e/results.json` and confirmed byte-identical to archived seg-v2 outputs.

| Category | Count | Definition |
|---|---|---|
| Text-layer statement records | **4,023** | Statements extracted from readable PDF pages (`totals.statements`) |
| UNPARSED records | **32** | One per unreadable page (31 GLYPH_IDS on label 000279-03380, 1 NO_TEXT on 000264-00840) |
| **Total unique records** | **4,055** | 4,023 + 32; the two populations are disjoint |
| Out-of-scope statements (AG_USE/DIRECTIONS) | **1,370** | OUT_OF_GUIDE_SCOPE in covered-section engine |
| Eligible-section (covered) statements | **2,653** | Statements in SIGNAL/KOOROC/RUP/MISUSE/FIRST_AID/PRECAUTIONARY/PPE/ENV/PHYSCHEM/STORAGE |
| — Proposed HYPOTHETICAL_EXACT (single) | **380** | 380 single-statement result objects |
| — Proposed HYPOTHETICAL_EXACT_SPAN (2-stmt) | **50** | 25 span result objects × 2 statements each |
| — Proposed statements total | **430** | (`proposedMatchStatements`) |
| — Proposed result objects total | **405** | (`proposedMatchResults`) |
| — Unmatched no-entry | **2,161** | No guide key found |
| — Unmatched partial-rejected | **62** | Entry key is a substring; rejected |
| — Ambiguous | **0** | |
| — Guard-failed-rejected | **0** | |
| Statements equal FLAGGED-pairing entry (excluded) | **25** | Not in proposed |
| Label-printed Spanish segments in denominator | **21** | Bilingual-page segments counted in eligibility denominator |

---

## 3. Coverage numerator and denominator

The G1 gate metric (docs/16 §5) requires:

- **Denominator:** every statement a human identifies in the PDF, including parser misses
- **Numerator:** gold statements for which the system returns MATCHED_* with the correct ES matching the gold's `goldGuideEntryId`

Both are **NOT COMPUTABLE** because gold annotation has not been performed.

The machine diagnostic share (16.2%) uses the **parser's statement count** (2,653) as denominator and counts **unverified hypothetical candidates** as numerator (430 statements). It is not the gate metric and must not be described as coverage.

| Measurement | Value | Denominator |
|---|---|---|
| Proposed match statements (diagnostic) | 430 | 2,653 parser-covered |
| Machine diagnostic share | **16.2%** | Parser, not gold-eligible |
| **Gate coverage (G1 metric)** | **NOT COMPUTABLE** | Requires gold |
| Accepted (MATCHED_*) results | **0** | — |
| Human-verified entries | **0** | — |

---

## 4. Per-label coverage

Gold-based per-label coverage: **NOT COMPUTABLE** (no gold annotations exist).

Machine diagnostic per label (from `reports/g1/implementation/seg-v2-e/per-label.csv`):

| Label | Statements | Covered | Proposed | Machine share |
|---|---|---|---|---|
| 000100-01295-20250703 | 132 | 110 | 23 | 20.9% |
| 000100-01442-20221214 | 173 | 156 | 24 | 15.4% |
| 000100-01615-20220401 | 173 | 93 | 6 | 6.5% |
| 000264-00840-20191007 | 149 | 132 | 17 | 12.9% |
| 000279-03315-20211119 | 229 | 128 | 23 | 18.0% |
| 000279-03329-20211119 | 223 | 123 | 19 | 15.5% |
| 000279-03380-20260629 | 31 | 0 | 0 | — (31 of 33 pages unreadable) |
| 005481-00577-20170801 | 164 | 122 | 23 | 18.9% |
| 005785-00022-20260817 | 320 | 253 | 28 | 11.1% |
| 011220-00039-20221202 | 245 | 178 | 24 | 13.5% |
| 019713-00568-20210521 | 108 | 94 | 9 | 9.6% |
| 034704-01078-20250709 | 284 | 119 | 18 | 15.1% |
| 042750-00101-20050630 | 409 | 61 | 9 | 14.8% |
| 042750-00157-20250303 | 111 | 80 | 13 | 16.3% |
| 062719-00370-20030313 | 166 | 137 | 49 | 35.8% |
| 070506-00346-20240228 | 164 | 119 | 15 | 12.6% |
| 081927-00064-20171019 | 229 | 201 | 36 | 17.9% |
| 087290-00035-20220824 | 310 | 181 | 29 | 16.0% |
| 089167-00098-20210802 | 169 | 154 | 27 | 17.5% |
| 089432-00001-20250821 | 234 | 212 | 36 | 17.0% |
| **Total** | **4,023** | **2,653** | **405 results / 430 stmts** | **16.2%** |

All percentages use the parser's covered count as denominator. The 405 proposed results are distributed across 19 labels (000279-03380 has 0 candidates due to unreadable pages). No label has more than 49 result objects.

---

## 5. Per-section measurements (parser denominator, diagnostic)

| Section | Segmented | Proposed stmts | Machine share | Notes |
|---|---|---|---|---|
| ENV | 193 | 4 | 2.1% | |
| FIRST_AID | 623 | 170 | 27.3% | Highest absolute count |
| KOOROC | 23 | 23 | 100% | All KOOROC statements matched a guide entry hypothetically |
| PHYSCHEM | 68 | 4 | 5.9% | |
| PPE | 567 | 110 | 19.4% | |
| PRECAUTIONARY | 204 | 53 | 26.0% | |
| RUP | 49 | 0 | 0% | No guide entry for RUP in POSITIONAL_OK + non-template |
| SIGNAL | 37 | 18 | 48.7% | High share; signal-word phrases short and formulaic |
| STORAGE | 889 | 48 | 5.4% | Largest section by count; lowest share |
| **Total covered** | **2,653** | **430** | **16.2%** | |

Gold-based per-section: NOT COMPUTABLE.

---

## 6. Proposed versus human-verified matches

| Category | Count |
|---|---|
| Proposed match result objects | **405** |
| — HYPOTHETICAL_EXACT | 380 (1 stmt each) |
| — HYPOTHETICAL_EXACT_SPAN | 25 (2 stmts each = 50 stmts) |
| Unique normalized English texts in proposed set | **57** |
| Human-verified Guide entries | **0 / 264** |
| Strictly accepted (MATCHED_*) results | **0** |
| Worker-facing Spanish published | **0** |
| Human-accepted gold annotations | **0** |

Proposed matches are unverified hypothetical ceiling estimates. None carry `es_text`. None enter a worker package. The 405 ≠ 430 discrepancy is a unit difference: 405 result objects, 430 statement IDs covered. Both are confirmed correct.

---

## 7. Safety and negation results

### From the safety report (all 405 proposed candidates checked)

| Check | Count |
|---|---|
| Candidates checked | 405 |
| **Safety violations** | **0** |
| Candidates with negation flag | 58 |
| Candidates with numbers flag | 31 |
| Candidates with PPE flag | 55 |
| Candidates with timePeriod flag | 25 |
| Candidates with firstAidRoute flag | 170 |

No safety violations were found among the 405 proposed (unverified, hypothetical) candidates. All safety flags are informational annotations for the human reviewer, not rejections.

**Zero violations means: no proposed candidate was found where the safety checks detected a problem the guards would not catch.** It does not mean the candidates are safe for publication — that requires human verification and gold audit.

### From the safety test suite (176 passed, 1 skipped)

| Test | Property | Result |
|---|---|---|
| PBT-MATCH-01 (provenance) | Every MATCHED_* esText ∈ verified ES set | PASS |
| PBT-MATCH-02 (negation) | Negation mutation never matches | PASS |
| PBT-MATCH-02b | Negation removal never matches | PASS |
| PBT-MATCH-03 (numbers) | Digit mutation never matches | PASS |
| PBT-MATCH-04 (determinism) | Shuffled guide order = identical results | PASS |
| PBT-MATCH-05 (no substring) | Entry EN + extra never matches | PASS |
| G1-C adversarial (48 tests) | Negation/prohibition/unit/PPE/ambiguity/gate | PASS |
| Corpus negation (10 tests) | Real guide entries: insert/remove/replace negation | PASS |
| Normalize PBTs | Idempotent, digits preserved, negation preserved | PASS |
| Quantities tests (40) | Unit/value/comparator detection | PASS |
| G1-D packet integrity (27) | All 264 entries, 20 labels, no fabricated decisions | PASS |

No regression counterexamples were discovered. No safety invariant was weakened. The G1-C test file is unmodified.

---

## 8. Provenance completeness

| Field | Count |
|---|---|
| Proposed records with complete provenance | **405 / 405** |
| Missing-by-field | **{}** (none) |
| Evidence granularity — STATEMENT | 310 |
| Evidence granularity — BLOCK | 69 |
| Evidence granularity — LINE_SHARED_WITH_ROUTE_HEADER | 26 |
| Printed-page number detected | 254 of 405 |

Every proposed match record carries all required provenance fields: source label ID/SHA-256/page/span, guide entry ID/edition/SHA-256/section/page/text, matcher/segmentation/normalization versions, guard results.

---

## 9. Human-review progress

| Item | Status | Count |
|---|---|---|
| Annotation packages created | Done | 20 reviewer-A + 5 reviewer-B |
| Guide verification CSVs exported | Done | 209 clean + 55 flagged |
| Annotation packages submitted | PENDING | 0 / 20 |
| Pages with page_status recorded | PENDING | 0 / 646 |
| Statement rows typed | PENDING | 0 |
| Signal words recorded | PENDING | 0 / 20 |
| Guide entries verified | PENDING | 0 / 264 |
| Guide entries rejected | PENDING | 0 |
| Reviewer-B labels submitted | PENDING | 0 / 4 |
| Adjudication rows resolved | PENDING | 0 |
| Gold files written | PENDING | 0 / 20 |
| Human audit verdicts | PENDING | 0 (no accepted matches to audit) |

---

## 10. Governance blockers

| Blocker | Reference | Status |
|---|---|---|
| DEC-001: 60% threshold confirmation | `docs/20` DEC-001 | **OPEN** — PO must record. Currently a proposal. Gate cannot PASS without this. |
| DEC-008: template instantiation rules | `docs/20` DEC-008 | **OPEN** — 0 templates active; 55 flagged entries include template candidates |
| Two-person audit rule | `docs/16` §6 | **OPEN** — auditor must not be the matcher author; solo project must state in final report |
| Reviewer-B extension policy | `review/reviewer-b-selection.json` | PENDING — applies if B's 4 labels cover < 20% of A's eligible statements |
| Unreadable-page PO decision | ANNOTATION-GUIDE.md §3 | PENDING — 32 pages marked UNREADABLE in seg-v2; reviewer reads visually, PO must decide |

None of these blockers has been resolved. None was invented or silently changed.

---

## 11. All test and benchmark results

| Step | Command | Tests / Checks | Result |
|---|---|---|---|
| Validator | `python benchmark/g1/validate.py` | 10 checks | 1 PASS, 9 PENDING |
| Official gate run | `python benchmark/g1/run.py` | gate decision | INCOMPLETE, exit 0 |
| Seg-v2 re-run | `python benchmark/g1/implementation.py seg-v2 reports/g1/implementation/seg-v2-e` | gate | INCOMPLETE, exit 0 |
| Reproducibility check | Python comparison script | 15 totals fields | All MATCH |
| Byte-identical check | SHA-256 comparison | 9 output files | All identical |
| Safety suite | `pytest test_g1c_safety.py + test_matcher.py + ...` | 176 | 176 passed, 1 skipped |
| G1-D packet suite | `pytest test_g1d_packets.py` | 27 | 27 passed |
| **Full suite** | `pytest pipeline/tests` | **887** | **886 passed, 1 skipped** |

The 1 skipped test is `test_corpus_exact_roundtrip_for_verified_entries` — it always skips when no VERIFIED entries exist, which is the correct state.

---

## 12. Frozen input integrity

| Artifact | SHA-256 | Unchanged since |
|---|---|---|
| Corpus manifest | `1246d237…d149` | G1-A |
| Corpus FROZEN.json | `cd3a74d1…04bd` | G1-A |
| Guide entries.json | `3fd63b2e…06` | G1-B |
| Guide source.json (wrapper) | `d214081f…3c` | G1-A |
| Guide PDF pinned SHA-256 | `03af2623…35` | G1-A |
| Official g1-results.json | `4bb19901…45` | G1-A (unchanged by G1-E run.py) |
| Seg-v2-e results.json | `0ea306d3…0c` | byte-identical to archived seg-v2 |
| Seg-v2-e proposed-matches.jsonl | `7661fa70…f8` | byte-identical to archived seg-v2 |
| G1-D manifest | `46819c1f…96` | G1-D |

All 20 frozen PDFs verified SHA-256 against corpus manifest (27-test `test_g1d_packets.py` suite confirmed).  
All annotation packages remain empty (statements.csv at generated baseline hash, confirmed by `test_annotation_packages_unmodified`).  
No gold file exists. No guide entry has been verified. No reviewer field has been filled.

---

## 13. Final gate decision

```
Decision: INCOMPLETE
```

Evaluated independently against every original G1 criterion (docs/16 §8):

| Criterion | Threshold | Measured | Decision |
|---|---|---|---|
| Corpus intact, 20 labels | Required | PASS | — |
| ≥ 10 DANGER/WARNING labels (human-recorded) | Required | 0 recorded | PENDING |
| Gold annotation complete (all 20 labels) | Required | 0 / 20 | PENDING |
| Reviewer B ≥ 20% of statements, agreement computed | Required | 0 / 4 submitted | PENDING |
| Disagreements adjudicated | Required | 0 rows resolved | PENDING |
| Guide entries relied on are human-verified | Required | 0 / 264 verified | PENDING |
| Human audit of every accepted match | Required | 0 accepted (N/A) | PASS (vacuous) |
| Coverage ≥ 60% | ≥ 0.60 | NOT COMPUTABLE | PENDING |
| Zero critical errors | 0 | NOT COMPUTABLE | PENDING |
| Zero negation errors | 0 | NOT COMPUTABLE | PENDING |
| DEC-001 threshold confirmed | Required | OPEN | BLOCKER |

**PASS requires every condition to be satisfied. Nine conditions are PENDING or OPEN. Coverage is NOT COMPUTABLE.**

The machine diagnostic share (16.2%) is not coverage. The 60% threshold is unchanged. No result of this run justifies raising or lowering the threshold without a human decision recorded in DEC-001.

No accepted match was produced. This is not evidence of safety; it reflects that zero Guide entries are human-verified. The property tests confirm the matcher is correct — if entries were verified and matches were accepted, the safety guards would apply — but absence of accepted matches cannot substitute for human review.

---

## Outputs

| Path | Description |
|---|---|
| `benchmark/g1/results/g1-results.json` | Official gate result (SHA-256 `4bb19901…45`) |
| `benchmark/g1/results/g1-report.md` | Official gate narrative |
| `reports/g1/FINAL-G1-RESULTS.json` | Copy of official gate result |
| `reports/g1/FINAL-G1-REPORT.md` | Copy of official gate narrative |
| `reports/g1/implementation/seg-v2/` | G1-B archived diagnostic (original) |
| `reports/g1/implementation/seg-v2-e/` | G1-E re-run diagnostic (byte-identical) |
| `reports/g1/d/` | G1-D human-review packets |
| `reports/g1/G1-E-REPORT.md` | This document |

---

*G1-E complete. Stopping. Awaiting NEXT instruction.*
