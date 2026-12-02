# G1-C Report: Safety-Critical Matcher Validation

**Status:** Complete. All tests pass. G1 remains INCOMPLETE (required human work is not done).

---

## 1. PBT-MATCH-01 through PBT-MATCH-05 implementation

| Property | Test file | Test name | Validates |
|---|---|---|---|
| PBT-MATCH-01 (provenance) | `test_matcher.py` | `test_PBT_MATCH_01_provenance_every_matched_es_is_a_verified_entry_string` | SAFE-001 |
| PBT-MATCH-01 extended | `test_g1c_safety.py` | `TestPBTMatch01Provenance::test_PBT_MATCH_01_all_matched_es_text_from_verified_set` | SAFE-001, SAFE-012 |
| PBT-MATCH-01 audit fields | `test_g1c_safety.py` | `test_matched_result_carries_all_required_audit_fields` | SAFE-012 |
| PBT-MATCH-02 (negation) | `test_matcher.py` | `test_PBT_MATCH_02_negation_mutation_never_matches` | SAFE-006 |
| PBT-MATCH-02 (removal) | `test_matcher.py` | `test_PBT_MATCH_02b_negation_removal_never_matches` | SAFE-006 |
| PBT-MATCH-02 extended | `test_g1c_safety.py` | `TestPBTMatch02Negation` (9 tests) | SAFE-006 |
| PBT-MATCH-02 corpus | `test_negation_corpus.py` | 8 tests on 264 real guide entries | SAFE-006 |
| PBT-MATCH-03 (numbers) | `test_matcher.py` | `test_PBT_MATCH_03_digit_mutation_never_matches` | SAFE-007 |
| PBT-MATCH-03 extended | `test_g1c_safety.py` | `TestPBTMatch03Numbers` (8 tests) | SAFE-007 |
| PBT-MATCH-04 (determinism) | `test_matcher.py` | `test_PBT_MATCH_04_determinism_across_guide_load_order` | NFR-009 |
| PBT-MATCH-04 extended | `test_g1c_safety.py` | `TestPBTMatch04Determinism` (2 tests) | NFR-009 |
| PBT-MATCH-05 (no substring) | `test_matcher.py` | `test_PBT_MATCH_05_no_substring_acceptance` | R-03 |
| PBT-MATCH-05 extended | `test_g1c_safety.py` | `test_PBT_MATCH_05_no_substring_acceptance_adversarial` | R-03 |

---

## 2. Mutation types and property coverage

| Mutation type | Test | Adversarial case |
|---|---|---|
| Negation insertion | PBT-MATCH-02 | "Rinse skin." → "Do not rinse skin." |
| Negation deletion | PBT-MATCH-02b, corpus | "Do not enter." → "Enter." |
| Prohibition→permission | `test_prohibition_becoming_permission…` | "Do not enter the treated area." entry vs "Enter the treated area." |
| Permission→prohibition | `test_permission_becoming_prohibition…` | "Enter the area if wearing PPE." entry vs "Do not enter the area if wearing PPE." |
| `unless` → `if` | `test_unless_changed_to_if_never_matches` | "unless advised by a doctor" → "if advised by a doctor" |
| `cannot` → `can` | `test_cannot_changed_to_can_never_matches` | "Cannot be used…" → "Can be used…" |
| Double negation ≠ single | `test_double_negation_is_distinct_from_single` | 2 negation tokens vs 1 |
| Digit change | PBT-MATCH-03, corpus | 12 → 13 fluid ounces; 48 → 24 hours |
| Quantity addition | `test_number_added_to_unnumbered_entry_never_matches` | "Consult a physician." + " for 24 hours." |
| Quantity removal | `test_number_removed_entirely_never_matches` | "Apply 2 pints…" → "Apply pints…" |
| Unit change (hours→minutes) | `test_changed_unit_never_matches` | 4 parametrized pairs (G-UNIT guard) |
| Time period change | `test_changed_time_period_never_matches` | 48 hours → 24 hours |
| Route conflict | `test_route_conflict_in_ppe_section_is_rejected` | G-ROUTE guard: EYES vs SWALLOWED |
| Ambiguous alignment | `TestAmbiguousAlignment` (4 tests) | G-AMB guard: two entries, different Spanish |
| Wrapped line / extra clause | `test_statement_with_extra_wrapped_clause_is_unmatched_partial` | PBT-MATCH-05 |
| OCR glyph-id artefact | `test_continuation_across_lines_does_not_produce_spurious_match` | `(cid:67)all a poison control center…` |
| Unicode injected chars | `test_unicode_normalization_cannot_create_a_spurious_match` | zero-width space + ® in statement text |
| Version mismatch | `TestVersionIntegrity` (2 tests) | audit binds labelSha256 at match time |
| Missing provenance | `test_missing_provenance_means_unverified_entry_never_matches` | NEEDS_MANUAL entry never contributes Spanish |
| Unreadable page (UNPARSED) | `test_unparsed_statement_never_matched` | UNPARSED role → never matched |
| Out-of-scope (AG_USE) | `test_ag_use_statement_never_matched` | G-SCOPE guard |
| Out-of-scope (DIRECTIONS) | `test_directions_section_never_matched` | G-SCOPE guard |
| G1 INCOMPLETE gate | `test_guide_matched_statement_blocked_when_g1_incomplete` | package validator: G1_GUIDE_GATE error |
| G1 NO_GO gate | `test_no_go_decision_also_blocks_guide_spanish` | package validator: G1_GUIDE_GATE error |
| G1 PASS allowed | `test_guide_matched_statement_allowed_when_g1_pass` | no G1_GUIDE_GATE with PASS + verified entry |

---

## 3. Counterexamples discovered

None. No matcher defect was found by any property test. The two initial failures during development were test-assertion errors (checked `guards` dict on `UNMATCHED_NO_ENTRY` / `UNMATCHED_PARTIAL` results, which carry an empty guards dict because the key lookup fails before guards run). Fixed in the same session before submission.

---

## 4. Defects fixed

| Defect | Root cause | Fix |
|---|---|---|
| Test assertion error in `test_prohibition_becoming_permission…` | Checked `r.guards.get("G-NEG") == "fail"` on a result that never reaches guards (key doesn't match, guards empty dict) | Removed the guard-dict assertion; the key fact — `r.status not in MATCHED and r.es_text is None` — is what SAFE-006 requires |
| Same in `test_permission_becoming_prohibition…` | Same root cause | Same fix |

No matcher code was changed. No safety invariant was relaxed.

---

## 5. Test results

### Focused G1-C tests (test_g1c_safety.py + existing PBT files)

| Run | Tests | Result | Time |
|---|---|---|---|
| Focused: test_matcher.py + test_negation_corpus.py + test_normalize.py + test_quantities.py | 102 | **101 passed, 1 skipped** | 20.00s |
| G1-C: test_g1c_safety.py (first run with failures) | 48 | 46 passed, 2 failed | 3.17s |
| G1-C: test_g1c_safety.py (after fix) | 48 | **48 passed** | 3.40s |

### Full Python suite

| Run | Tests | Result | Time |
|---|---|---|---|
| Full suite run 1 | 860 | **859 passed, 1 skipped** | 81.71s |
| Full suite run 2 | 860 | **859 passed, 1 skipped** | 69.01s |

The 1 skipped test is `test_corpus_exact_roundtrip_for_verified_entries` — it skips when no VERIFIED guide entries exist (the skip condition is correctly stated: "no VERIFIED guide entries exist (human verification pending)").

The 1 warning is a third-party library (`fastapi/starlette`) deprecation that predates this work and is not from project code.

---

## 6. G1-B metric reconciliation

| Category | v1 baseline | v2 (seg-v2) | Notes |
|---|---|---|---|
| **1. Total extracted statement records** | 4,796 | 4,023 | ↓ 773 (see breakdown) |
| **2. UNPARSED records (unreadable pages)** | 0 | 32 | 31 GLYPH_IDS + 1 NO_TEXT |
| **3. OUT_OF_SCOPE records (AG_USE/DIRECTIONS)** | 1,397 | 1,370 | Slight decrease from splits |
| **4. Eligible-section (covered) statements** | 3,399 | 2,653 | ↓ 746 (see breakdown) |
| **5. Proposed matches (hypothetical, unverified)** | 420 | 430 | ↑ 10 from route-prefix splits |
| **6. Human-verified Guide matches** | 0 | 0 | No VERIFIED entries |
| **7. Human-accepted gold annotations** | 0 | 0 | Human work not started |

### 773-statement reduction breakdown

| Label | Cause | v1 statements | v2 statements | Reduction |
|---|---|---|---|---|
| 000279-03380-20260629 | 31 pages (p3–p33) are GLYPH_IDS with cid ratio 0.67–0.94; v2 records 31 UNPARSED | 754 | 31 + 31 UNPARSED | 723 |
| 000264-00840-20191007 | 1 page (p20) has only 2 characters (NO_TEXT); v2 records 1 UNPARSED | 150 | 149 + 1 UNPARSED | 1 |
| Other 18 labels (net) | Route-prefix splits add rows; continuation joins reduce rows; margin page-number removal | — | — | 49 |
| **Total** | | **4,796** | **4,023 + 32** | **773** |

### Why v1/v2 percentages are not compared

The two denominators differ: v2's covered count is 746 fewer because label 000279-03380 contributed 673 STORAGE statements in v1 that were entirely on GLYPH_IDS pages. Those 673 statements had opaque text and would never produce correct matches; removing them (and reporting them as UNPARSED) is the correct diagnostic signal. The v1 "12.4% hypothetical share" and v2 "16.2% proposed share" use different denominators and are not comparable.

---

## 7. Proposed matches vs verified matches

| Category | Count |
|---|---|
| Proposed match statements (hypothetical; entry pairing_ok, unverified) | 430 |
| Proposed match results (some are SPAN, covering multiple statements) | 405 |
| Unique normalized English texts in proposed set | 57 |
| Statements matching a FLAGGED-pairing entry (excluded from proposed) | 25 |
| Human-verified Guide entries | **0** |
| Strictly accepted (MATCHED_*) results | **0** |
| Worker-facing Spanish published | **0** |

Proposed matches are **diagnostic only**. They are hypothetical ceiling estimates produced by temporarily treating unverified entries as if verified. They carry no Spanish (`es_text` is `None` on all HYPOTHETICAL_* results), no audit records, and they never enter a worker package. The 405 proposed results show what the matcher *could* produce once human verification completes, subject to gold annotation confirming eligibility.

---

## 8. Remaining human-review dependencies

The following are human-only actions (not performable by any agent):

1. **Guide entry verification (DATA-006):** A human reviewer must verify each of the 264 STGPL guide entries extracted from the pinned PDF (SHA-256 `03af2623...`). Currently 0 of 264 are VERIFIED.
2. **Gold annotation (docs/16 §4):** Reviewer A must annotate all 20 corpus labels (0 submitted). Reviewer B must independently re-annotate ≥ 20% (≥ 4 labels). Disagreements must be adjudicated.
3. **Human audit of accepted matches (docs/16 §6):** Every `MATCHED_*` result must be audited with the two-person rule. Currently 0 accepted matches exist so no audit is pending, but this gate applies when matches are produced after verification.
4. **Attestations and signal-word recording:** Each submission requires the reviewer's independence attestation. Human-recorded signal words needed for all 20 labels (10 must be DANGER/WARNING per docs/16 §2).
5. **G1 PASS decision:** Requires all of the above plus coverage ≥ 60% with 0 critical errors and 0 negation errors. The 60% threshold is recorded in DEC-001 and may not be lowered without an explicit human decision.

---

## 9. G1 gate status

**INCOMPLETE.** The machine-enforced gate checks:

| Check | Status |
|---|---|
| Corpus frozen and intact (20 labels, hashes match manifest) | PASS |
| Human-verified Guide entries | PENDING (0 of 264) |
| Reviewer A annotated all 20 labels | PENDING (0 submitted) |
| Every statement row well-formed | PENDING (no rows) |
| Signal words: ≥ 10 DANGER/WARNING | PENDING (0 recorded) |
| Disagreements adjudicated | PENDING |
| Gold files for all 20 labels | PENDING (0 of 20) |
| Reviewer B coverage ≥ 20% with agreement | PENDING |
| Attestations for all submissions | PENDING |
| Coverage ≥ 60% with 0 critical/negation errors | NOT COMPUTABLE |

**G1 remains INCOMPLETE. The 60% threshold is unchanged. This report does not alter that status.**

No capability gate has been marked PASS. No worker-facing Spanish has been published. The proposed machine diagnostics (405 hypothetical match results) are archived in `reports/g1/implementation/seg-v2/proposed-matches.jsonl` and are for review-preparation purposes only.

---

*G1-C ended. Awaiting instruction for G1-D.*
