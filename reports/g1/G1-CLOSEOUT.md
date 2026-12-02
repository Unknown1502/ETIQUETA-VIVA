# G1 Close-Out

**Date:** 2026-12-01 · **G1 decision: INCOMPLETE (unchanged)** · Read-mostly milestone; no matcher, segmenter or benchmark code changed; frozen data untouched; no coverage was raised.

All figures below were reproduced read-only this session. Every number names its source file. No reviewer, result or approval was invented; no threshold, denominator or gate status was changed; no Spanish was generated.

---

## 1. Pilot figures — reproduction (read-only)

All four figures reproduce exactly. Source for every figure: `reports/g1/pilot/PILOT-COVERAGE.json` → `machineMeasurements.pooledCoreSections` / `pooledAllCoveredSections` (categories computed by `benchmark/g1/pilot.py`, segmentation-independent token analysis of the 3 pilot PDFs: 000100-01295-20250703, 089432-00001-20250821, 042750-00157-20250303).

| Figure | Numerator | Denominator | Population | Rules |
|---|---|---|---|---|
| **30.05%** (B2, core) | 64 = EXACT 57 + EXACT_UNUSABLE_PAIR 0 + STREAM_COVERED 7 | 213 parser statements | 5 core sections (SIGNAL, KOOROC, FIRST_AID, PRECAUTIONARY, PPE), pooled, statement level, 3 labels | Statements exactly equal to guide English, or wholly covered by a guide phrase stream; flagged pairs assumed resolved by humans |
| **21.23%** (B2, all) | 86 = EXACT 63 + EXACT_UNUSABLE_PAIR 7 + STREAM_COVERED 16 | 405 parser statements | all 10 covered sections, pooled | same rule |
| **58.18%** (extreme diagnostic, core) | 64 | 110 (= 213 − 103 NO_COUNTERPART) | core sections | **not a legitimate scenario**: wrongly treats every no-counterpart statement as non-eligible |
| **50.59%** (extreme diagnostic, all) | 86 | 170 (= 405 − 235) | all covered sections | same illegitimate bound |
| **37.09%** (forbidden-fuzzy diagnostic, core) | 79 (= 64 + 15 NEAR_VARIANT) | 213 | core sections | requires fuzzy matching, which the rules forbid; shown as a bound only |

Also verified: ceiling A (exact only) = 26.76% core / 15.56% all; engine would match 27.70% core if every entry were verified. Every JSON value reproduced to 4+ decimals by an independent script. **No figure differed; nothing was adjusted.**

Caveats carried from the source file's own provenance block: denominators are parser statements, so parser misses are not counted and swept-in non-safety text may inflate the denominator. These are diagnostics, not gate values.

---

## 2. Loss breakdown — 34 sampled unmatched statements (3 pilot labels)

Population: 329 unmatched covered-section statements (UNMATCHED_NO_ENTRY + UNMATCHED_PARTIAL) across the 3 pilot labels in `reports/g1/implementation/seg-v2-e/unmatched-statements.csv`. Deterministic sample of 34 (seed 20261126). Per-statement evidence computed: best guide token overlap (entry id, Jaccard, shared tokens), partial-entry relation, flagged-entry equality, segmentation ops.

Classification rule (stated so it can be contested): all-shared-tokens or Jaccard ≥ 0.40 with one entry → **G** (semantic/near-variant); statement tokens a proper subset of a multi-sentence guide entry's tokens → **F** (guide structure: the entry only matches as a complete span); Spanish or non-safety/legal/marketing text inside a covered section → **C** (section classification); bare section titles → **I** (header eligibility is an annotator decision, ANNOTATION-GUIDE §4); otherwise → **A** (genuine guide absence). **B** (extraction/OCR), **E** (normalization) and **H** (provenance) had zero occurrences in the sample.

| Cat | n | Record IDs (statementId) | Evidence |
|---|---|---|---|
| A — genuine Guide absence | 6 | 000100-01295-20250703:p60:s102 (pesticide wastes acutely hazardous); 089432-00001-20250821:p3:s25 (gastric lavage note, 6/16 tokens), p3:s35 (CHEMTREC line), p44:s179, p44:s195 (container-size headers), p44:s214 (rinsing intro) | overlap < 40%, no structure issue; product-specific and legal/operational text |
| B — extraction/OCR | 0 | — | sample contained no glyph-id rows; the pilot labels have 0 unreadable pages (the 32 unreadable pages sit on labels outside the pilot) |
| C — section classification | 8 | 089432:p3:s39 (marketing in FIRST_AID), p3:s47, p3:s49, p3:s60, p3:s62 (label-printed Spanish: PELIGRO…, CAUSA LESIONES…, ALERTA…, INFORMACIÓN…), p45:s236 (warranty text in STORAGE); 042750-00157-20250303:p10:s108, p10:s109 (limitation-of-liability text) | non-safety or non-English text counted inside covered sections; these are the "swept-in" denominator-inflation candidates (and s47/s49/s60/s62 are among the 21 labelPrintedSpanishSegments) |
| D — segmentation | 0 | — | no sampled row was a fragment that a boundary fix would reunite (continuation-joined rows already merged) |
| E — normalization | 0 | — | no case where a different key would have matched; normalization is property-tested idempotent and word-preserving |
| F — Guide structure (span/entry granularity) | 5 | 000100-01295-20250703:p60:s114 (Repeat this procedure two more times); 089432:p44:s197 (fill 1/4 full), p44:s228 (10 percent full), p44:s229 (agitate 2 minutes), p44:s232 (repeat rinsing) | each statement's tokens are a proper subset of one multi-sentence rinsing guide entry (6.10.3-010 / 6.10.4-007); the entry only matches as a complete span, and the label's neighbouring sentences differ |
| G — semantic mismatch (near variant) | 10 | 000100:p4:s31 (allergic reaction, J 0.80), 000100:p6:s65 (drift, 0.45 shared 5/11); 042750:p4:s30 (long sleeve shirt, 0.67), p4:s42 (remove clothing, 7/7), p4:s48 (toxic to fish, 0.73), p4:s53 (groundwater, 11/14), p10:s90 (handle container, 5/11); 089432:p4:s69 (harmful if absorbed, 2/5), p4:s70 (do not breathe spray mist, 5/5), p44:s175 (container recycling, 0.77 with bracketed variants) | the guide has a related entry with different wording; matching would require fuzzy matching or generated Spanish — both forbidden |
| H — provenance | 0 | — | no match was rejected for provenance; all 405 proposed records have complete provenance |
| I — ambiguous | 5 | 000100:p60:s101 (Pesticide Disposal), p6:s62 (Environmental Hazards); 089432:p43:s149 (STORAGE AND DISPOSAL), p5:s116 (PHYSICAL AND CHEMICAL HAZARDS), p5:s98 (ENGINEERING CONTROLS) | bare section titles: whether a header without content is an eligible statement is an annotator decision (ANNOTATION-GUIDE §4) |

Sum: 34. The dominant real losses are **G (near-variant wording, 29%)**, **A (genuine guide absence, 18%)**, **C (classification/swept-in text, 24%)** and **F (guide granularity, 15%)**. Only C and I can shrink the denominator, and the §1 extreme diagnostic already shows that even removing *every* no-counterpart statement (far more than C+I) leaves coverage below 60%.

### Representativeness (measurable features only)

| Feature | 3 pilot labels | other 17 |
|---|---|---|
| PDF pages | 61, 12, 50 (median 50) | median 33, range 8–49 — the pilot is on the large side |
| Unreadable (cid) pages | 0 | 32 on 2 labels (31 on 000279-03380, 1 on 000264-00840) — **the pilot misses the corpus's one unreadable pathology** |
| Covered statements | 110, 80, 212 (median 110) | median 128, range 0–253 — within range |
| Booklet style | 3/3 | 16/17 |
| First-aid table | 3/3 | 15/17 |

The pilot labels resemble the other 17 on booklet style, first-aid tables and covered-statement range; they are larger than the median and contain none of the corpus's unreadable pages. **No representativeness claim beyond these features.**

---

## 3. Required gap — 60% vs best evidence-supported ceiling (all PROJECTIONs)

Anchor numbers: core pool 213 statements; best legitimate ceiling (B2) 64 matches. 60% of 213 = 128. All-covered pool 405; ceiling 86; 60% = 243.

| # | Scenario (all PROJECTION) | Projected core coverage | Gap to 60% | Basis |
|---|---|---|---|---|
| P1 | **PROJECTION — pilot ceiling holds; all 264 guide entries verified by humans** | ≈ 30% (engine-would-match 27.7%) | **−64 matches (need 128, ceiling 64)** | B2 ceiling assumes humans resolve every flagged pair; verification cannot add matches the text does not support |
| P2 | **PROJECTION — human gold trims the denominator (removes every swept-in/ambiguous statement)** | ≈ 30–58% | still < 60% even at the impossible 58.18% bound | removing every no-counterpart statement (more than all C+I categories) gives 58.18%; the loss sample shows the no-counterpart population is genuine safety text, so the real trim lands far below 58% |
| P3 | **PROJECTION — near-variant wording included (forbidden) or guide grows** | 37.09% with fuzzy matching (forbidden); > 60% only if the guide's exact coverage roughly doubles or registrants adopt guide wording | −49 matches even at the forbidden 37.09% bound | near variants are 15/213; rules forbid fuzzy matching and generated Spanish; per-statement human translation exists (ADR-002 Path C) but 100+ reviewed translations is a different mechanism than Guide matching and the full effort is 34–48.6 h |

**Conclusion: no scenario closes the gap. The 60% threshold is not achievable under the current metric on this evidence.**

---

## 4. Recommendation — one of three

**COMPLETE A LIMITED HUMAN PILOT FIRST.**

Reasoning: the negative finding currently rests entirely on machine analysis (strong: three independent bounds, all below 60%), but no human has looked at any of it. A limited pilot — reviewer A annotates the smallest label (042750-00157-20250303, 12 pages, ~1.5–2 h), reviewer B independently re-annotates it (~1 h), and an ES/SAF reviewer verifies the 54 pilot guide entries (~1–2 h) — converts the machine finding into human-confirmed evidence for roughly 4–5 h of qualified human time before the owner records the close. If the pilot confirms the ceiling, the owner records G1 as a negative finding with human corroboration. If it surprises, the full-effort decision is revisited with real data. The alternative (closing now as NOT ACHIEVED) is defensible but rests on machine-only evidence; PAUSE AND REASSESS defers a decision the evidence already bounds tightly. G1 stays INCOMPLETE in every case.

---

## 5. Owner decision brief

### DEC-001 — coverage threshold/denominator

- **Current state:** PROPOSED, option (a): 60% micro-averaged over human-identified eligible statements. Applied by the benchmark, never confirmed by a human.
- **Options:** (a) confirm 60% micro as-is; (b) 60% micro + per-label floor; (c) other (any change to threshold or denominator, including rescoping the guide capability, is a PO decision — docs/16 §9 forbids lowering after seeing results without one).
- **Consequences:** confirming (a) with this evidence means G1 will close NOT ACHIEVED on coverage; the attainable ceiling (~30% legitimate) must be reported per docs/16 §9. Any threshold change must be recorded before it is applied and cannot be justified by the observed numbers alone.
- **Recommendation:** confirm (a) unchanged, accept the negative finding, and record the ceiling.
- **Approval wording (paste, filling the date):**
  > "DEC-001 DECIDED by PO on [YYYY-MM-DD]: option (a) confirmed. The G1 gate remains ≥ 60% micro-averaged end-to-end coverage over every human-identified eligible statement, 0 critical errors, 0 negation errors, 100% audit. Threshold and denominator are not lowered. The pilot evidence of a ~30% attainable ceiling is accepted as the recorded basis for closing G1 as NOT ACHIEVED (negative finding) rather than NO_GO-coverage, subject to the limited human pilot in the G1 close-out recommendation."

### DEC-008 — template rules

- **Current state:** OPEN. 1 template candidate among 264 entries, inactive; 55 flagged pairings unresolved.
- **Options:** write and ES+SAF-verify an instantiation rule for the single template, or reject it; resolve the 55 flagged pairings via the override workflow or reject them.
- **Consequences:** negligible coverage impact (1 template); unresolved flags keep those entries unmatchable.
- **Recommendation:** resolve as part of the P3 guide verification (the 54 pilot candidates already include the relevant flagged entries); reject the template unless its rule is written and verified.
- **Approval wording:**
  > "DEC-008 DECIDED by ES-reviewer and SAF-reviewer on [YYYY-MM-DD]: template entry [entryId] instantiation rule [attached/verified against the guide PDF | REJECTED]. Flagged pairings resolved per the verification records in verification.json."

### Unreadable-page treatment

- **Current state:** unrecorded. 32 pages machine-detected unreadable (31 GLYPH_IDS on 000279-03380-20260629; 1 NO_TEXT on 000264-00840-20191007). ANNOTATION-GUIDE §3: UNREADABLE blocks completion, needs a documented PO decision; the corpus is frozen (no label swaps).
- **Options:** (i) the annotator reads the pages visually and records statements found; (ii) exclude the pages from the denominator with the exclusion documented; (iii) another documented treatment.
- **Consequences:** choice (i) is the most faithful (the PDF renders where the text layer is glyph-ids); (ii) shrinks the denominator — which cannot rescue 60% per §1.
- **Recommendation:** (i), recorded before annotating those two labels.
- **Approval wording:**
  > "PO decision [YYYY-MM-DD]: pages [list] of [labelIds], machine-unreadable, are to be read visually by the annotator; statements found are recorded as gold rows. No page is excluded from the denominator."

### Reviewer qualifications

- **Current state:** role names only (ES-reviewer, SAF-reviewer, annotator-A, reviewer-B, adjudicator, auditor) with separation-of-duty rules; **no document defines what qualifies a person to hold any role**.
- **Options:** define criteria now (e.g. ES-reviewer: native Spanish speaker with pesticide-label familiarity; SAF: bilingual safety professional) and record them, or accept the role legend and disclose the gap.
- **Consequences:** until defined, reviewer competence claims in the write-up must be limited to "role-recorded, criteria not formalised".
- **Recommendation:** define minimal written criteria in the invitation (below) and have the owner adopt them with the invitation.
- **Approval wording:**
  > "PO, [YYYY-MM-DD]: reviewer qualification criteria adopted: ES-reviewer = native Spanish speaker, working knowledge of pesticide label text; SAF-reviewer = safety reviewer able to check negation/number/PPE preservation against a source PDF; annotators = able to read EPA label PDFs and follow the annotation guide. Roles are recorded by name in the attestation; personal data beyond the name is not stored."

### Auditor / two-person audit

- **Current state:** 0 accepted matches, so nothing to audit; the two-person rule (docs/16 §6) requires an auditor who is not the matcher author, or a stated solo deviation.
- **Options:** designate a second qualified human as auditor, or record the solo deviation.
- **Consequences:** becomes binding the moment verification + gold produce accepted matches (i.e., in any post-close demo run).
- **Recommendation:** if the limited pilot produces accepted matches, name the auditor in the invitation; otherwise record the deviation statement.
- **Approval wording:**
  > "PO, [YYYY-MM-DD]: [Auditor: [name/role], who did not author the matcher, will audit every accepted match.] | [Solo-project deviation per docs/16 §6: no second qualified auditor is available; every accepted match will be flagged as unaudited in all public material.]"

---

## 6. Reviewer invitation draft (NOT sent)

To: [candidate ES-reviewer / SAF-reviewer / annotator]
From: [owner]
Subject: Etiqueta Viva — paid/credited human review: G1 feasibility pilot (3 h) + bilingual paraquat label associations (1–2 h)

**What we built.** Etiqueta Viva is a worker-safety tool that shows the Spanish safety statements of EPA pesticide labels, sourced only from (1) the EPA Spanish Translation Guide (STGPL 2nd ed.), (2) Spanish already printed in EPA-accepted labeling, or (3) human-reviewed translation. Nothing is machine-translated; a deterministic matcher decides whether a label sentence is byte-identical to a verified guide entry.

**What we need.** Two independent pieces of human judgement, ~4–5 hours total.

*Part 1 — G1 feasibility pilot (≈3 h).*
- **Annotator A** (any reviewer): read one 12-page EPA label PDF (`042750-00157-20250303`) and record its eligible safety statements in a prepared CSV (page, section, eligibility, guide entry if an exact one exists). Package: `benchmark/g1/annotation/reviewer-a/042750-00157-20250303/`. ~1.5–2 h.
- **Reviewer B** (a different person, must not see A's work): the same label, independently. ~1 h.
- **ES/SAF reviewer**: verify 54 guide entries against the guide PDF (English and Spanish row-equality, numerals and negation preserved) in `reports/g1/pilot/PILOT-GUIDE-VERIFICATION.csv`. ~1–2 h.

*Part 2 — paraquat bilingual label (Path A), 35 row pairs (≈1–2 h).*
- Verify 35 proposed English↔Spanish pairs copied verbatim from the bilingual tables (pages 42–49) of `087290-00035-20220824` (WILLOWOOD PARAQUAT CONCENTRATE, EPA Reg. 87290-35, accepted 2022-08-24) in `reports/release/source-candidates/087290-00035-20220824/row-candidates.csv`, using the supplied 2× page images. For each pair: confirm the English and Spanish sit on the same table row and were copied correctly, then record a decision. These, once confirmed, become "Spanish text in EPA-accepted labeling" — the app's strongest worker-facing Spanish source.

**Competence evidence we will record (per the adopted criteria):** your native/working Spanish, any pesticide-label or agricultural-safety experience, and your role. Name and role only; no other personal data is stored. Reviewer names are recorded in the sheets; the verification workflow stores the role, not personal data.

**Data handling.** You work from the frozen corpus PDFs and the pinned STGPL 2nd ed. PDF (SHA-256 recorded). Sheets are CSV; verdicts are imported by a tool that refuses stale or edited source text. No Spanish is typed by you for the guide (you only confirm what is printed); the paraquat pairs are verbatim copies you confirm, not text you write.

**Separation of duties.** Annotator A and Reviewer B must be different people and must not see each other's sheets before submission. The guide verifier and the label-pair confirmer should ideally differ from the annotators; the auditor of any accepted match must not be the matcher author. Attestation text (required at submission): "I read the original PDF and the EPA Spanish Translation Guide directly. These annotations were typed by me…".

**What happens next.** If the pilot confirms the machine ceiling (~30% against a 60% gate), G1 closes as an honest negative finding and the demo rests on the paraquat Path A rows; if it surprises, we revisit the full annotation with real data. Either way your review is credited in the write-up.

---

## 7. Verification runs (this session, once each)

| Run | Command | Result |
|---|---|---|
| Full Python suite | `python -m pytest pipeline/tests -q` | **886 passed, 1 skipped** (0.1% — the verified-guide roundtrip skip), 81.83s |
| Benchmark reproducibility | `python benchmark/g1/implementation.py seg-v2 reports/g1/implementation/seg-v2-closeout` | exit 0; **all 9 output files byte-identical** to the archived G1-B run; totals identical (4,023 / 32 / 2,653 / 405 / 430 / 16.2%) |
| Pilot figures | independent recomputation script | all four figures reproduce exactly |

**Artifact hashes (SHA-256):**

| Artifact | Hash |
|---|---|
| `benchmark/g1/results/g1-results.json` | `4bb19901a4766181a34cf36a762cb4acdf2edf1b58e662ccfd2a7a5e967be745` |
| `benchmark/g1/corpus/manifest.json` | `1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149` |
| `benchmark/g1/corpus/FROZEN.json` | `cd3a74d159f7851f032b0143382c0a267ece6329b791874c57b39922741e04bd` |
| `data/guide/STGPL-2e-2024-12/entries.json` | `3fd63b2e38d86327704194b19e4f449940b85795c46410ebd5719c9db06c9906` |
| `reports/g1/pilot/PILOT-COVERAGE.json` | `3f10fd53d3bbedf060be7509ec847d348880dcb834afb53880a0059c57a11946` |
| `reports/g1/implementation/seg-v2/results.json` (= `seg-v2-e`, = `seg-v2-closeout`) | `0ea306d3295337a5523806f1d553554b6eaaa7421c728650303b2c19c6b1fe0c` |
| `reports/g1/implementation/seg-v2/proposed-matches.jsonl` (= reruns) | `7661fa70e9f1853df478aeb175f1ab92b126765feae485a82a0a134a45a7a4f8` |
| `reports/g1/d/manifest.json` (G1-D packets) | `46819c1fb30af63d831be5a9f4628136b68b7314c80bb4fdca10dcfb37970c96` |

---

## 8. Position for the owner and the write-up (honest summary)

- The frozen 20-label corpus, the deterministic matcher and the whole verification chain are built, tested (886 tests) and byte-reproducible.
- Zero worker-facing Spanish has been published; zero guide entries are verified; zero gold exists. G1 is INCOMPLETE by its own criteria, which is the correct, honest status.
- Three independent bounds place the attainable Guide-matching ceiling at ~30% (21% over all sections) against the 60% gate; even a forbidden-fuzzy bound is 37%; even an impossible denominator gives 58.18%. The 60% gate is not reachable under the current metric. The dominant losses are near-variant wording (29% of the sample), genuine guide absence (18%), swept-in non-safety text (24%) and guide granularity (15%).
- The recommended path is a 4–5 h limited human pilot to convert the machine finding into human-confirmed evidence, then a recorded negative finding.
- The worker demo does not depend on G1: the 35 paraquat bilingual rows (Path A, EPA-accepted labeling) are prepared for human confirmation and can carry the demo's Spanish regardless of the G1 outcome.
- Nothing in this close-out invented a reviewer, a result, a threshold change, a denominator change, Spanish text, or a PASS.

**G1 remains INCOMPLETE.** Stopped after this report.
