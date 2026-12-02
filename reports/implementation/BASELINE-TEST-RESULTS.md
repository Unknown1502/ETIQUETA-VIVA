# Baseline test results (Phase 0, before any implementation in this directive)

Captured by running the commands below against the repository exactly as it was at the start of this phase. Environment: Windows, Python 3.11.1, Node 22.17.1, pytest 9.1.1.

| Check | Command | Result |
|---|---|---|
| Test suite | `python -m pytest pipeline/tests -q` | **311 passed, 1 skipped**, 20.8 s, exit 0 |
| Project safety scans | `python scripts/kiro_hook.py task-complete` | tests, Spanish-literal guard, forbidden constructs, guide provenance, G1 results integrity, `.kiro` structure: all PASS |
| Corpus integrity | `python benchmark/g1/freeze.py check --seed` | `CORPUS INTACT` (20 labels, hashes, seeded order re-derived) |
| G1 completeness | `python benchmark/g1/validate.py --no-write` | **INCOMPLETE**, exit 1 (every human check PENDING; coverage NOT COMPUTABLE) |
| Lint | `ruff check pipeline/ev_pipeline benchmark scripts` | **148 findings** (71 unused `noqa`, 23 regex-flag style, 8 loop-variable closures, 8 import order, 7 unused imports, the rest style). 120 are auto-fixable. None is a known behaviour defect, but 8 `B023` need inspection |
| Types | `mypy --strict pipeline/ev_pipeline/match pipeline/ev_pipeline/guide` | **FAIL, 4 errors** (steering requires this to be clean): `guide/verify.py:49`, `match/engine.py:165`, `match/engine.py:176`, `guide/ingest.py:84` |

The one skipped test needs a human-VERIFIED guide entry and skips honestly while none exists.

## Findings preserved from the G1 pilot (authoritative; not re-derived here)
- Pooled exact clean-phrase coverage across covered sections: 15.6%. Including flagged pairs: 21.2%.
- Core sections: 26.8% exact clean; 30.0% with segmentation fixes.
- The 58.2% figure is a sensitivity bound under an impossible denominator. It is **not** a coverage measurement.
- Human annotations: none. Guide verification: none (0 of 264). Human-dependent metrics: `null`.
- G1: **INCOMPLETE**. Formal verdict: not established. The 60% threshold is unchanged.
- Engineering recommendation for the exact-guide-only scope: stop that scope.

## Gaps this baseline exposes (fixed later in this directive, or recorded as blocked)
1. mypy-strict errors in the safety-critical modules (fix first; cheap and required by steering).
2. No `.gitignore`, and the folder is not a git repository, so "committed before" claims rest on file hashes only.
3. `pipeline/ev_pipeline/package` does not exist: nothing builds the per-label package a worker app could read.
4. No application code of any kind exists (`app/`, `mcp/`, `power/`, `schemas/` are absent).
