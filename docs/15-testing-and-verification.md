# 15 — Testing and Verification

Related: [10](10-spanish-matching-engine.md) · [14](14-safety-security-and-privacy.md) · [16](16-coverage-gate-protocol.md) · steering [coding-and-testing-standards](../.kiro/steering/coding-and-testing-standards.md)

**Nothing in this document has been executed yet.** Tools: `pytest` + `hypothesis` (pipeline), `vitest` + `fast-check` (app logic), Playwright (E2E), axe-core (a11y). Test IDs are referenced from requirements and from `tasks.md`.

## 1. Unit tests (examples are binding specifications)
| ID | Target | Case | Expected |
|---|---|---|---|
| UT-REG-01 | `normalize_regno` | `" 352 – 384 "` | `352-384` |
| UT-REG-02 | | `"000352-00384"` | `352-384` |
| UT-REG-03 | | `"1448-113-63288"` | `1448-113-63288` |
| UT-REG-04 | | `"352384"` | INVALID |
| UT-REG-05 | | `"CA-120004"` | SLN_UNSUPPORTED |
| UT-REG-06 | | `"352-384a"` | INVALID |
| UT-OCR-01 | candidate extraction | text `"EPA Reg. No. 352-384  EPA Est. 352-TX-001"` | candidates `[352-384]`, anchored = true; establishment number **not** a candidate |
| UT-OCR-02 | | `"Reg No 352–384 or 352-3841"` | both, ranked by anchor/confidence, none dropped |
| UT-ALIAS-01 | alias map from fixture V8 | query `352-384` | product `61842-55`, aliasKind `PREVIOUS_TRANSFER` |
| UT-ALIAS-02 | collision | alias → 2 products | both returned |
| UT-NORM-01 | `key` | `"Do not induce vomiting."` | `"do not induce vomiting"` |
| UT-NORM-02 | | `"Wash  with soap – water®"` | `"wash with soap - water"` |
| UT-MATCH-01 | exact | statement EN == verified entry EN | `MATCHED_EXACT`, esText == entry ES |
| UT-MATCH-02 | partial | statement = entry EN + " unless advised by a doctor" | `UNMATCHED_PARTIAL`, no esText |
| UT-MATCH-03 | unverified entry | EN equals an entry with `NEEDS_MANUAL` | `UNMATCHED_UNVERIFIED_ENTRY` |
| UT-MATCH-04 | ambiguity | EN equals 2 entries with different ES | `UNMATCHED_AMBIGUOUS` |
| UT-MATCH-05 | span | 3 consecutive statements == the 3-sentence 6.5.1 zinc-phosphide entry | one `MATCHED_EXACT_SPAN` covering 3 IDs |
| UT-MATCH-06 | out of scope | AG_USE REI sentence | `OUT_OF_GUIDE_SCOPE` |
| UT-PPE-01 | list association | header + 3 items, items matched | each item result keeps `listHeaderId`; order preserved |
| UT-ROUTE-01 | route guard | route `EYES`, entry prefixed "If swallowed" | `UNMATCHED_GUARD_FAILED(G-ROUTE)` |
| UT-REI-01 | package builder | any package | no field matching `/countdown|expir|reentry_at|safe_at/i`; AG_USE statements have no esText |
| UT-RENDER-01 | RenderGuard | esText altered by one char | downgrade to unmatched |
| UT-RENDER-02 | StatementCard | UNMATCHED | exact notice string present, no ES content node |
| UT-PKG-01 | validator | statements from 2 labelFileIds | exit 6 |

## 2. Property-based tests (Hypothesis / fast-check)
Each property names the requirement it validates. Counterexamples are shrunk and **saved as regression fixtures** in `pipeline/tests/regressions/` (Hypothesis example database committed plus explicit `@example` decorators).

| ID | Property (for all generated inputs…) | Generators | Validates |
|---|---|---|---|
| PBT-NORM-01 | `key(key(s)) == key(s)` | unicode text incl. quotes, dashes, NBSP, ®, zero-width | NFR-009 |
| PBT-NORM-02 | `digits(key(s)) == digits(NFKC(s))` | text with interleaved numbers/ranges | SAFE-007 |
| PBT-NORM-03 | `neg(key(s)) == neg(casefold(NFKC(s)))` | sentences with injected `not/no/never/unless/n't` | SAFE-006 |
| PBT-REG-01 | `normalize_regno` is idempotent and output ∈ regex or error | random digit/separator strings | FR-001 |
| PBT-MATCH-01 (provenance) | every `MATCHED_*` esText ∈ verified ES set ∪ verified template instantiations | random statements built from guide EN with mutations (insert/delete word, swap case, add negation, change number) | SAFE-001 |
| PBT-MATCH-02 (negation) | if a mutation adds or removes a negation token from a guide EN, the result is never MATCHED with that entry's ES | mutation generator | SAFE-006 |
| PBT-MATCH-03 (numbers) | changing any digit in a matched statement → not MATCHED to the same entry | digit-mutation generator | SAFE-007 |
| PBT-MATCH-04 (determinism) | `match(x) == match(x)` across 2 runs and shuffled guide-entry load order | permutations | NFR-009 |
| PBT-MATCH-05 (no substring) | `s = entryEN + " " + random_clause` → never MATCHED | random clauses | R-03 |
| PBT-TPL-01 | slot values containing negation, terminators or > 6 tokens → rejected | slot generator | SAFE-010 |
| PBT-TPL-02 | CHOICE slot output ES alternative index == EN alternative index | alternatives | SAFE-010 |
| PBT-SER-01 | `parse(canonical(pkg)) == pkg` and `canonical` is byte-stable | random packages from schema | NFR-009 |
| PBT-PKG-01 | `integrity.canonicalSha256` changes iff content changes | mutations | SAFE-016 |
| PBT-PKG-02 | a package never contains statements from > 1 `labelFileId` | random assembly | SAFE-005 |
| PBT-SEG-01 | concatenating all statement rawText + UNPARSED rawText of a section == the section text (modulo recorded offset ops) | synthetic labels from templates | DATA-011 (nothing dropped) |
| PBT-REI-01 | for any package, no AG_USE statement has esText and no time-valued field exists | random packages | SAFE-013 |
| PBT-RENDER-01 (fast-check) | for any MatchResult with non-MATCHED status, the rendered DOM contains the notice and no element with `lang="es"` holding content text | random results | SAFE-003 |

## 3. Integration tests
| ID | Scope | Fixture |
|---|---|---|
| IT-PPLS-01 | client parses the recorded `352-384` response (V8) and builds the alias map | `pipeline/tests/fixtures/ppls_352-384.json` (recorded in task 0.2) |
| IT-PPLS-02 | schema drift: remove `pdffiles` → `SCHEMA_DRIFT_ERROR` | mutated fixture |
| IT-LABEL-01 | refuses to download a pdffile not present in the raw JSON | — |
| IT-GUIDE-01 | guide build on the pinned PDF reproduces the entry count and hashes in `ingest-report.md` | STGPL PDF |
| IT-PIPE-01 | segment → match → package on 3 G1 labels; validator passes; package hash stable over two runs | G1 PDFs |
| IT-ALIAS-01 | end-to-end alias from the query `352-384` to the package for `61842-55` | — |

## 4. End-to-end (Playwright, mobile emulation + real-device manual runs)
E2E-01 type Reg. No. → product → first aid (≤3 interactions) · E2E-03 OCR with 2 candidates → confirmation required · E2E-05 version selection persists, date visible · E2E-08 unmatched card copy · E2E-09 source screen fields complete · E2E-11 save/remove product · E2E-14 not-in-catalog copy · E2E-15 print view (Phase 5) · E2E-NET network blocked to `*.epa.gov` during the entire run (NFR-006).

## 5. Regression and corpus tests
- **REG-CORPUS:** all G1 labels with gold annotations run on every pipeline change (hook, [17](17-kiro-engineering-strategy.md)). Fail if `criticalErrors > 0`, or if coverage drops > 1 percentage point vs the committed baseline `benchmark/g1/results/baseline.json`.
- **REG-DET-01:** build all packages twice → identical hashes.

## 6. Offline tests (GATE-002, on real devices; protocol in [13 §7](13-offline-pwa-and-audio.md))
OFF-01 cold start airplane mode · OFF-02 open saved product · OFF-03 offline search · OFF-04 interrupted save leaves nothing visible · OFF-05 audio plays offline · OFF-06 after device restart · OFF-07 iOS Home-Screen install path · OFF-08 SW update while offline does not break reading.

Device matrix (to fill when executed): `device | OS | browser | date | tester role | OFF-01…08 result | evidence link`.

## 7. Audio tests (GATE-003)
AUD-01 every shipped asset APPROVED · AUD-02 binding check `assetId` ↔ entry/ES hash · AUD-03 loudness within range (scripted) · AUD-04 human intelligibility review log complete.

## 8. Accessibility tests
A11Y-01 axe-core, 0 serious/critical · A11Y-02 TalkBack pass on SCR-08/09/10 · A11Y-03 VoiceOver pass · A11Y-04 200% text zoom without loss · A11Y-05 target sizes ≥ 56 px (scripted bounding-box check) · A11Y-06 `lang` attributes correct.

## 9. Failure-injection tests
FI-01 truncated package bytes → INTEGRITY refusal · FI-02 package with altered esText but correct outer hash (simulated build bug) → RenderGuard downgrade · FI-03 quota exceeded on save · FI-04 OCR worker throws → manual entry offered · FI-05 PPLS returns HTML error page with 200 → schema error · FI-06 PDF parse timeout → `PARSE_FAILED`, no package.
