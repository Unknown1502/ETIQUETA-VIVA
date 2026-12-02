# Implementation baseline

Captured: 2026-11-27, before the policy reconciliation and TypeScript/Preact migration requested by the principal-engineer execution directive.

## Preservation

The workspace is **not a Git repository** (`git status --short --branch` returned `fatal: not a git repository`). Before structural changes, a complete archive was written outside the workspace:

- Archive: `C:\Users\prajw\evtmp\kiroween-pre-reconciliation-2026-11-27.zip`
- SHA-256: `6499ef242921acaf8243710f1704d1f699fd07d756b60e84c0163cc11d2984e0`
- Files: 3,272
- Source bytes: 169,494,602
- Archive bytes: 22,013,118
- Excluded transient directories: `__pycache__`, `.hypothesis`, `.pytest_cache`, `node_modules`, `.venv`

The frozen G1 corpus and its historical results remain inside the archive and in place in the workspace.

## Actual baseline checks

| Check | Command | Actual result |
|---|---|---|
| Complete Python suite | `python -m pytest pipeline/tests -q` through the capture helper | **722 passed, 1 skipped**, exit 0, 75.81 s |
| Worker module tests | `node --test app/tests/packages.test.mjs app/tests/identity.test.mjs app/tests/sync.test.mjs` | **67 passed**, exit 0 |
| Edited employer/language tests | `pytest pipeline/tests/test_employer_site.py pipeline/tests/test_official_label.py -q` | **67 passed**, exit 0 |
| Safety-critical types | `mypy --strict pipeline/ev_pipeline/{match,guide,translate,employer}` | **Success: no issues in 21 files**, exit 0 |
| Completion checks | `python scripts/kiro_hook.py task-complete` | tests, Spanish-literal guard, forbidden constructs, guide provenance, G1 integrity and Kiro config: **PASS**, exit 0 |
| Frozen corpus | `python benchmark/g1/freeze.py check --seed` | `CORPUS INTACT`, exit 0 |
| Vacuous assertion scan | local scanner over `pipeline/tests/test_*.py` | **0 found** |
| G1 benchmark | `python -m ev_pipeline.cli bench g1` | **INCOMPLETE**, exit 0; human-dependent metrics remain `null` |
| Full Python lint | `ruff check pipeline benchmark scripts` | **FAIL: 220 findings**, 172 auto-fixable; exit 1 |

The skipped Python test requires a genuinely human-verified Guide entry. There are currently 0 verified entries, so the skip is expected and must remain explicit.

## G1 facts preserved

- Frozen corpus: 20 labels.
- Corpus integrity: intact.
- Guide entries: 264 total, 0 human-verified.
- Human annotation: 0 of 20 labels complete.
- G1 decision: `INCOMPLETE`.
- Coverage and other human-dependent metrics: `null`, not zero.
- Threshold: 60%, unchanged.
- The feasibility pilot's machine verdict remains `NOT_SUPPORTIVE`; it is not G1.
- The 58.2% figure remains a sensitivity bound, not measured coverage.

## Baseline interpretation

The repository already contains substantial implementation and tests, but it is not a release candidate. The worker frontend is plain JavaScript, has no package manager/build configuration, and does not satisfy the mandatory TypeScript/Preact/idb/JSON-i18n standard. Browser and physical-device evidence is absent. The internal review service and multi-source resolution engine exist and have extensive tests, but their policy was not yet reconciled with steering or the Kiro spec at this baseline.
