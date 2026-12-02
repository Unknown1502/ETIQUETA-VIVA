# G1 Feasibility Pilot — P1–P3 Report

**Scope:** the documented pilot only (P1–P3 of `benchmark/g1/HUMAN-WORKFLOW.md` §Pilot). P4–P6 (adjudication, human-dependent metrics, audit) are not applicable until the human steps exist. No full-annotation effort was started.

**G1 decision: INCOMPLETE (unchanged). Threshold unchanged at 60%. Frozen corpus, 264 Guide entries, G1-A–G1-E outputs, reviewer packets and all source hashes preserved.**

---

## 1. P1, P2, P3 results

| Step | Defined scope (HUMAN-WORKFLOW.md) | Status | Evidence |
|---|---|---|---|
| P1 — Annotator A annotates 3 pilot labels (000100-01295-20250703, 089432-00001-20250821, 042750-00157-20250303), submits with `--attest` | 4–6 h human | **PENDING — 0/3 submitted (NOT_STARTED)** | packages exist at `benchmark/g1/annotation/reviewer-a/<label>/`, statements.csv empty at baseline hashes |
| P2 — Reviewer B independently annotates 042750-00157-20250303 (must not see A's work) | ~1 h human | **PENDING — 0/1 submitted** | package exists at `annotation/reviewer-b/042750-00157-20250303/` |
| P3 — ES/SAF reviewer verifies the 54 candidate guide entries against the guide PDF | 1–2 h human | **PENDING — 0/54 verdicts (all blank)** | `reports/g1/pilot/PILOT-GUIDE-VERIFICATION.csv`, 54 rows, every reviewer column empty |

**These steps require actual qualified human reviewers. The agent did not act as reviewer and did not invent any human decision.** All materials are prepared and verified ready (see §4). The machine part of the pilot — selection, segmentation-independent statement analysis, ceiling computation, candidate-entry extraction, status tooling — is complete and was re-verified this session.

Actual human effort expended: **0 hours** (no human reviewer performed work). Outstanding review work: everything in the table above, exactly as scoped.

---

## 2. Verified coverage calculation (the "30% ceiling")

Recomputed from primary category counts in `reports/g1/pilot/PILOT-COVERAGE.json` (independent script; every figure reproduces the recorded JSON to 4+ decimals).

**Definition (from `pilot.py` `pool()`):** segmentation-independent analysis — statements are analysed by token overlap with guide phrase tokens, not by the parser's matcher.

### Pooled core sections (SIGNAL, KOOROC, FIRST_AID, PRECAUTIONARY, PPE) — 3 pilot labels

| Quantity | Value |
|---|---|
| Denominator | **213 parser-extracted statements** in core sections |
| Numerator (ceiling B2) | **64** = EXACT 57 + EXACT_UNUSABLE_PAIR 0 + STREAM_COVERED 7 |
| **Ceiling B2 (the "30%")** | **64 / 213 = 30.05%** |
| Ceiling A (exact, usable pairs only) | 57 / 213 = 26.76% |
| Ceiling C (+ near variants, requires forbidden fuzzy matching) | 79 / 213 = 37.09% — **not achievable under the rules** |
| Engine would match if every entry were verified | 27.70% |
| NO_COUNTERPART (no guide counterpart exists) | 103 (48.4%) |
| RELATED (guide has a related, non-equal phrase) | 26 (12.2%) |
| NEAR_VARIANT (wording differs; needs fuzzy/generated Spanish) | 15 (7.0%) |
| PARTIAL (segmentation-fixable) | 5 (2.3%) |

### Pooled all covered sections (10 sections)

| Quantity | Value |
|---|---|
| Denominator | 405 statements |
| Ceiling B2 | 86 / 405 = **21.23%** |
| Ceiling C (forbidden) | 29.88% |

### Answers to the required questions

- **Exact numerator:** 64 (EXACT 57 + flagged-pair-exact 0 + stream-covered 7) for the core-sections pool.
- **Exact denominator:** 213 parser-extracted statements in the five core sections of the 3 pilot labels. **Not the G1 gold denominator** — the gate denominator is every human-identified eligible statement (all 10 covered sections, including parser misses).
- **Included/excluded populations:** included = statements in guide-covered sections of the 3 pilot PDFs. Excluded = out-of-scope sections (AG_USE/DIRECTIONS), EPA letter pages, and (by construction of the ceiling) every statement without an exact guide counterpart.
- **Pooled or macro:** **pooled** (micro) — the decision rule fixed before looking at the numbers takes the more generous of the two pooled figures (core 30.05% vs all-sections 21.23%). Per-label figures exist but never decide.
- **Statement or label level:** **statement level** (occurrence counts), pooled across the 3 labels.
- **Could human verification legitimately raise the numerator?** Marginally at most: ceiling B2 already assumes humans resolve every flagged pairing (EXACT_UNUSABLE_PAIR counted) and count stream-covered statements. The only further increases are NEAR_VARIANT (+7 percentage points, requires fuzzy matching — forbidden) or PARTIAL (segmentation fixes already covered in ceiling B = 30.05%, no additional statements). Human gold can also **lower the true denominator** if the parser swept non-safety text into covered sections — this is the one mechanism that could raise the ratio.
- **Is 60% mathematically achievable under the current metric?** **No, within any legitimate bound the pilot can construct:**
  - Impossible best case — wrongly dropping every NO_COUNTERPART statement from the denominator: 64/110 = **58.18%** (core), 86/170 = **50.59%** (all sections). Still below 60%.
  - To reach 60% at numerator 64, the core denominator would have to be ≤ 106 — i.e. **half of all core-section statements would have to be non-eligible**. The pilot's own sampling shows the NO_COUNTERPART population is dominated by genuine product-specific safety text, not swept-in non-safety text.
  - Ceiling C (37.09%) — the absolute upper bound even with fuzzy matching — is below 60%, and fuzzy matching is forbidden anyway.
  - Caveats (both directions): parser denominators miss parser misses (would lower coverage) and may include swept-in non-safety text (would raise coverage if removed). The impossible-bound shows the conclusion survives the most extreme form of the second caveat.

**The 30.05% figure is confirmed as the most generous legitimate deterministic ceiling on the pilot sample, and 60% is not achievable on this evidence.**

The official coverage formula was not changed. No G1 metric was modified.

---

## 3. Reassessment of the 30% ceiling

Unchanged and now independently reproduced: **30.05%** (core sections, pooled, statement level, ceiling B2). The `pilot_report.py` re-run this session confirms: `machineVerdict: NOT_SUPPORTIVE, best: 0.3005, humanDependent: PENDING`.

---

## 4. Pilot packet integrity (verified this session)

| Item | State |
|---|---|
| Pilot selection | 3 labels per the pre-written rule (PILOT-SELECTION.md); third label chosen by seed 20261126 |
| Annotation packages | 3 reviewer-A + 1 reviewer-B, statements.csv at empty baseline hashes, no SUBMISSION.json |
| Guide verification sheet | 54 candidate entries, every reviewer column blank, all `NEEDS_MANUAL` |
| Gold annotation template | 0 rows |
| Frozen corpus | 20 PDFs match manifest (`1246d237…d149`) |
| Guide | 264 entries (`3fd63b2e…06`), PDF pinned (`03af2623…335`), 0 verified |
| G1 official results | unchanged, byte-identical to G1-A baseline |
| Pilot status command | `python benchmark/g1/pilot_report.py` → exit 0 |

---

## 5. Feasibility of achieving 60% (decision analysis)

- **Option A (proceed with full annotation because the pilot supports a credible path to 60%): NOT supported by the evidence.** Every deterministic ceiling the pilot can construct is below 60%, including the impossible best case (58.18%).
- **Option B (revise scope via authorised governance decision): not chosen and not taken.** DEC-001 remains PROPOSED; the 60% threshold is unchanged. Any revision is the PO's recorded decision (docs/16 §9, DEC-001, stage-7 fallback).
- **Option C (stop full annotation because the benchmark cannot reasonably satisfy the acceptance criteria): supported by the machine evidence.** The pilot's own decision document already recommends: "Do not start the full 20-label annotation as currently scoped… If you want human confirmation first, annotate only the smallest label."

**Recommendation (evidence-based, decision reserved to the PO): Option C, with one cheap confirmation option.** The machine analysis is segmentation-independent and its bound survives every legitimate adjustment, but the human steps P1–P3 could not be executed in this session (no human reviewer available to the agent). If the PO wants human eyes on the conclusion before accepting it, the smallest label (042750-00157-20250303, 12 pages, ~0.8–1.1 h for B plus A's annotation of the same label) is the cheapest confirmation. Otherwise the full 34–48.6 h annotation effort should not be started under the current threshold.

---

## 6. Remaining governance blockers (unchanged)

DEC-001 threshold confirmation (PROPOSED); DEC-008 template rules + 55 flagged entries (OPEN); unreadable-page PO decision (unrecorded; blocks 000279-03380/000264-00840); auditor designation or solo-deviation statement; reviewer qualification criteria undefined; plus every human step in §1.

---

## 7. G1 status

**INCOMPLETE.** Coverage NOT COMPUTABLE (0/20 gold). 0/264 guide entries verified. 0 accepted matches. No PASS, no NO_GO recorded by this pilot. The G1 gate criteria and the 60% threshold are untouched. Stopping after the pilot. The full annotation effort was **not** started. Awaiting NEXT instruction.
