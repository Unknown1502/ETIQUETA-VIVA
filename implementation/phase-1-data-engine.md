# Phase 1: EPA Data Engine

**Objective:** reliable, provenance-complete product lookup, label download, alias resolution and version management for the release catalog.
**Spec tasks:** 1.1–1.4 · **Docs:** [08](../docs/08-data-sources-and-ingestion.md), [11](../docs/11-domain-data-models.md), [12 §1–2](../docs/12-api-contracts.md)

## Entry criteria
- G1 = PASS recorded (task 0.12).
- PPLS schema re-validated against a fresh response (record the date in docs/08 §2).

## Deliverables
| Deliverable | Path | Verified by |
|---|---|---|
| Alias map incl. transfers, label-file reg nos, collisions | `pipeline/ev_pipeline/ppls/aliases.py` | UT-ALIAS-01/02, IT-ALIAS-01 (V8 fixture: 352-384 → 61842-55; V12: 100-60 → 83884-5) |
| Snapshot manifest + immutable dataset versions | `pipeline/ev_pipeline/snapshot/` | manifest schema test |
| Version listing + `ev refresh` | `pipeline/ev_pipeline/snapshot/refresh.py` | modified-fixture test |
| Network politeness | `pipeline/ev_pipeline/ppls/client.py` | task 1.4 tests (429/503/timeout/404) |
| Catalog product list (proposed: G1 20 + ≤ 30 more; DEC-013) | `catalog/products.txt` with a reason per product | PO review |

## Exit criteria
- `ev ppls fetch` and `ev labels fetch` work for every catalog product, or the failures are listed in the run report.
- No URL is constructed except from `pdffile` (IT-LABEL-01 green).
- The DATA-008 provenance fields are present in every artifact.

## Risks
- Distributor numbers (`C-P-D`): unobserved behaviour. Keep them out unless PPLS provides the mapping (DEC-017).
- API slowness (one PDF took minutes on 2026-11-25). Run fetches in the background; keep the snapshot; never re-fetch during the demo.
