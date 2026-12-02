# 16 — Coverage Gate Protocol (G1 / GATE-001)

Related: [09](09-pdf-parsing-and-segmentation.md) · [10](10-spanish-matching-engine.md) · [implementation/phase-0](../implementation/phase-0-coverage-gate.md) · [20 DEC-001](20-open-decisions-and-risks.md)

**Status: NOT RUN.** Nothing below is a result. G1 is the first implementation milestone. If it fails, full product implementation stops (stage-4/stage-7 kill criterion).

## 1. Gate definition (preliminary, project-level; **not an EPA requirement**)
| Criterion | Threshold |
|---|---|
| Corpus | 20 real agricultural labels from PPLS, ≥ 10 with signal word DANGER or WARNING (on the label itself) |
| End-to-end matching coverage | ≥ 60% (micro-averaged over all gold eligible statements) |
| Negation errors | 0 |
| False accepted safety translations (critical errors, [14 §1](14-safety-security-and-privacy.md)) | 0 |
| Manual audit | 100% of accepted matches audited by a human |

The 60% threshold and micro-averaging are proposals pending human confirmation (DEC-001).

## 2. Corpus selection (reproducible)
1. **Source lists**, recorded with access date:
   - (a) EPA's Restricted Use Products report (download URL and date recorded at task time; [UNVERIFIED] whether a machine-readable list is currently published, so if unavailable, document and use (b) only);
   - (b) a seed list assembled from active agricultural products with WPS "Agricultural Use Requirements" boxes, each Reg. No. justified in `corpus/selection-log.md`.
2. Eligibility per label:
   - `product_status == "Active"`;
   - latest `pdffile` has a text layer;
   - contains an AGRICULTURAL USE REQUIREMENTS section (WPS-covered);
   - the label's own signal-word statement is recorded.
3. Diversity constraints: ≥ 8 distinct registrants; ≥ 3 formulation types; ≥ 2 booklet-style labels; ≥ 2 labels with first-aid tables; include the T6 labels `000100-01295-20250703` and `089432-00001-20250821` as known-hard cases.
4. Ordering: candidates are sorted by Reg. No.; a fixed random seed (`20261126`) shuffles them; the first 20 that meet all constraints are taken. Every skip is logged with its reason.
5. Freeze `benchmark/g1/corpus/manifest.json` with `{queryRegNo, productId, labelFileId, labelRegNo, acceptedDate, sha256, bytes, signalWordOnLabel, registrant}` before any annotation. **Labels must not be swapped after seeing results.**
6. Optional cross-check subset: up to 5 labels that also appear in PNASH Labels Now (E22) for semantic comparison. Their translations are not committed (DEC-012).

## 3. What counts as an eligible statement (denominator)
Eligible statement = every statement, header with content, or list item that appears in a **guide-covered section** of the label: SIGNAL, KOOROC, RUP, MISUSE, FIRST_AID, PRECAUTIONARY, PPE, ENV, PHYSCHEM, STORAGE ([09 §6](09-pdf-parsing-and-segmentation.md)).
- Identified **by a human reading the PDF**, not by the parser.
- **Including** statements the parser fails to extract.
- **Including** product-specific statements that have no guide entry.
- Each repeated occurrence in booklet labels counts once per occurrence.
- Excluded, but reported separately: AG_USE (REI etc.), DIRECTIONS, marketing, the EPA letter pages.

## 4. Gold annotation format (`benchmark/g1/gold/{labelFileId}.jsonl`, one line per eligible statement)
```json
{"goldId":"089432-00001-20250821:g017","page":2,"section":"FIRST_AID","route":"SWALLOWED","listHeaderGoldId":null,
 "text":"Have person sip a glass of water if able to swallow.",
 "hasNegation":false,"numbers":[],
 "goldGuideEntryId":"STGPL2-6.5.3-00x",  "goldMatchType":"EXACT",
 "annotator":"A","reviewer":"B","notes":""}
```
- `goldGuideEntryId` is `null` when no verified guide entry corresponds exactly or by a verified template. The annotator searches the corpus via `ev guide search` / MCP `guide_search`; the decision is human.
- Procedure: annotator A annotates all 20 labels. Reviewer B independently re-annotates ≥ 20% of statements (≥ 4 full labels, chosen by seed). Disagreements are resolved and logged. Inter-annotator agreement (percent agreement on `goldGuideEntryId`) is reported.
- Time budget risk: ~1,000+ statements → DEC-014.

## 5. Metrics (all computed by `ev bench g1`)
| Metric | Definition |
|---|---|
| Extraction recall | gold statements whose normalized text equals some extracted statement (same page) ÷ gold eligible total |
| **End-to-end coverage (gate)** | gold statements for which the system shows a `MATCHED_*` result whose esText equals the ES of `goldGuideEntryId` (or of the verified template instantiation) ÷ **gold eligible total** |
| Attainable ceiling | gold statements with non-null `goldGuideEntryId` ÷ gold eligible total (the most the guide could give) |
| Match precision | correct accepted matches ÷ all accepted matches (accepted matches with no gold counterpart count as incorrect) |
| Critical errors | accepted matches judged wrong in the human audit (any reason) |
| Negation errors | critical errors where negation differs |
| Template errors | accepted template matches with any wrong slot |
| Per-label coverage | same as gate metric, per label |
| Per-section coverage | per section ID |
| Danger/Warning subset coverage | gate metric on that subset |
| Uncertainty | 95% interval for coverage by label-level bootstrap (10,000 resamples, seed 20261126), reported but **not** used for the decision |

An accepted match on a statement the human did not mark eligible (for example from an excluded section) counts against precision and is audited.

## 6. Human audit of accepted matches
- For **every** `MATCHED_*` result, the auditor views the label PDF page (bbox highlighted), the English source, the guide EN/ES and the slots.
- Verdict per match: `CORRECT` or `CRITICAL_ERROR(reason)` where reason ∈ {negation, number/unit, route, PPE association, template slot, wrong entry, boundary}.
- Recorded in `benchmark/g1/audit/audit.jsonl`.
- The auditor must not be the person who wrote the matcher code for that change (two-person rule where the team allows; if solo, state it in the report).

## 7. Outputs (machine-readable + report)
- `benchmark/g1/results/g1-results.json` (`coverage-eval.v1`, [11](11-domain-data-models.md)) including `runId`, `datasetVersion`, `corpusManifestSha256`, `goldSha256`, `engineVersion`, `corpusVersion`, all metrics, per-label, per-section, CI.
- `benchmark/g1/results/g1-report.md`: tables, worst 5 labels with failure taxonomy (segmentation miss / no guide entry / guard rejection / template not verified), and **decision**.
- `benchmark/g1/results/baseline.json`: committed on PASS for regression (REG-CORPUS).

## 8. Decision rule
```text
if any(criticalErrors) or negationErrors > 0:            NO_GO (safety)  — fix, re-run allowed; corpus frozen
elif audit incomplete or gold review incomplete:          INCOMPLETE      — not a pass
elif coverage >= 0.60:                                    PASS
else:                                                     NO_GO (coverage)
```
- Re-runs after engine fixes are allowed. **The corpus and gold annotations may not change after first results**, except for documented annotation errors, each logged with before/after and approved by the reviewer.
- A NO_GO on coverage must report the attainable ceiling. If the ceiling itself is < 60%, the guide cannot support the promise no matter how good the parser is, and that is reported as such.

## 9. If NO_GO
Write `g1-report.md` with the failure analysis, update [20](20-open-decisions-and-risks.md) (DEC-001), stop Phases 1–6, and return to the stage-7 fallback decision (Exhume as a weak alternate, or "NO CANDIDATE IS STRONG ENOUGH YET"). Do not lower the threshold to rescue the project without an explicit human decision recorded in DEC-001.
