# Phase 0: Research and G1 Coverage Spike

**Objective:** produce an honest PASS / NO_GO / INCOMPLETE on GATE-001 before any UI work.
**Spec tasks:** 0.1.1–0.12 in [tasks.md](../.kiro/specs/etiqueta-viva/tasks.md) · **Protocol:** [docs/16](../docs/16-coverage-gate-protocol.md) · **Engine spec:** [docs/10](../docs/10-spanish-matching-engine.md), [docs/09](../docs/09-pdf-parsing-and-segmentation.md)

## Entry criteria
- This documentation package has been approved by the human PO.
- DEC-001 (threshold/aggregation) has been confirmed or amended by the PO and recorded.
- DEC-014 annotation staffing has been assigned. Who is annotator A, and who is reviewer B?
- Python 3.11, Node 22 available. `pdfplumber` installed (not present on 2026-11-26).

## Work breakdown and order
| Step | Tasks | Who | Proposed time budget |
|---|---|---|---|
| 1 | 0.1.1–0.1.3 scaffolding, schemas | ENG | 2 h |
| 2 | 0.1.5–0.1.6 hook dispatcher, test-on-save hook, PreTaskExec payload capture + gate hook | ENG | 1.5 h |
| 3 | 0.2 PPLS client + downloader | ENG | 2 h |
| 4 | 0.3 corpus selection + freeze (**must precede any gold annotation**) | ENG + PO | 2 h |
| 5 | 0.4.1–0.4.2 guide ingestion + index | ENG | 3 h |
| 6 | 0.4.3 guide verification (all entries) | ES + SAF | 3–5 h (entry count unknown until 0.4.1) |
| 7 | 0.5–0.8 normalization, extraction, segmentation, matcher | ENG | 8–10 h |
| 8 | 0.9 gold annotation, in parallel with step 7 | A + B | 10–15 h total; **schedule-critical** |
| 9 | 0.10 benchmark runner | ENG | 2 h |
| 10 | 0.11 run + human audit of every accepted match | Auditor ≠ matcher author where possible | 2–4 h |
| 11 | 0.12 publish decision | PO | 1 h |

Steps 7 and 8 run in parallel. The annotator uses the MCP `guide_search` (or `ev guide search`) only to look up entries. **Annotators must not see matcher output for their labels before finishing them**; otherwise the gold is biased.

## Reproducibility requirements
- `manifest.json` committed before the first gold file (git order is the evidence).
- Seed `20261126` for selection and bootstrap.
- `g1-results.json` records the corpus manifest hash, gold hash, engine version and guide corpus version.
- Anyone can re-run `ev bench g1` offline from the committed corpus, gold and guide.

## Exit criteria
- `benchmark/g1/results/g1-results.json` exists with decision PASS, NO_GO, or INCOMPLETE.
- `g1-report.md` includes the metrics table, per-label and per-section tables, attainable ceiling, failure taxonomy, CI, audit summary, and the annotator agreement figure.
- README, docs/00 §9 and docs/20 DEC-001 are updated with the **actual** result.
- **If NO_GO:** Phases 1–6 do not start. Return to the stage-7 fallback decision with the PO.

## Blockers and rollback
- Guide entries unverifiable in time → coverage will be low; report it honestly as such. **Never** use unverified entries.
- Corpus label unusable after freezing (e.g. no text layer discovered late) → record it, replace only via the documented procedure (next eligible candidate in seeded order), and log it in `selection-log.md`.
