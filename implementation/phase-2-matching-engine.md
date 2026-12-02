# Phase 2: Deterministic Matching Engine (completion)

**Objective:** take the Phase 0 matcher to release quality. That means templates (verified only), packages, validators, catalog, determinism and regression.
**Spec tasks:** 2.1–2.5 · **Docs:** [10](../docs/10-spanish-matching-engine.md), [11](../docs/11-domain-data-models.md), [14](../docs/14-safety-security-and-privacy.md), [15 §2](../docs/15-testing-and-verification.md)

## Entry criteria
- G1 = PASS.
- `baseline.json` committed.

## Deliverables
| Deliverable | Path | Verified by |
|---|---|---|
| Template engine (inactive unless ES + SAF verified) | `pipeline/ev_pipeline/match/templates.py` | PBT-TPL-01/02 |
| Package builder + validators (all SAFE invariants in docs/10 §7) | `pipeline/ev_pipeline/package/` | UT-PKG-01, UT-REI-01, PBT-PKG-01/02, PBT-SER-01, PBT-REI-01 |
| Catalog index | `app/public/data/catalog.json` (generated) | schema test |
| Determinism | CI job `packages-determinism` | REG-DET-01 |
| Regression gate | `ev bench g1 --regression` | REG-CORPUS |

## Rules specific to this phase
- Enabling a template is a **product decision**: record it in DEC-008, with the reviewer roles, then re-run G1 regression. Coverage gained from a template is reported separately.
- Any change in `ev_pipeline.match` → bugfix or feature spec task, hook run, regression run. No silent edits.

## Exit criteria
- Packages are built for every catalog product.
- 0 validator failures among shipped packages.
- Regression: 0 critical errors, and coverage ≥ the baseline minus 1 pp.
- Two consecutive builds produce identical hashes.
