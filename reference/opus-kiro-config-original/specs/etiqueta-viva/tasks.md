# Implementation Plan

Rules for every task:
- A task is complete only when its listed tests exist and pass, and its completion criteria are met.
- Requirement numbers refer to `requirements.md`; IDs in brackets refer to `docs/02`.
- **Phase 1–6 tasks must not start until task 0.12 records G1 = PASS.** The gate hook from task 0.1.6 enforces this once it exists.
- Tasks marked **[HUMAN]** need a person. Kiro must not complete them by itself.

## Phase 0: G1 coverage gate (no UI)

- [ ] 0.1 Repository scaffolding
- [ ] 0.1.1 Create the Python pipeline skeleton
  - Files: `pipeline/pyproject.toml` (Python 3.11; deps `pdfplumber`, `httpx`, `jsonschema`, `pydantic>=2`, `hypothesis`, `pytest`, `mypy`, `ruff`), `pipeline/ev_pipeline/__init__.py`, `pipeline/ev_pipeline/cli.py` (subcommand stubs per `docs/12` §2 returning exit 2 "not implemented")
  - Tests: `pipeline/tests/test_cli_smoke.py` (help lists all subcommands)
  - Done when: `python -m ev_pipeline.cli --help` lists ppls, labels, guide, segment, match, package, audio, bench, refresh
  - _Requirements: 17.1_
- [ ] 0.1.2 Add repo hygiene
  - Files: `.gitignore` (venv, node_modules, `.env*`, `snapshot/` except G1 corpus; **must not contain `.kiro`**), `scripts/check_kiro_not_ignored.py`, LICENSE (**blocked on DEC-012 PO decision**)
  - Tests: `pipeline/tests/test_repo_hygiene.py` asserts `.kiro` is not ignored (`git check-ignore -q .kiro` returns non-zero)
  - _Requirements: 17.1_
- [ ] 0.1.3 Add JSON Schemas v1
  - Files: `schemas/{statement,guide-entry,match-result,audit-record,coverage-eval,product-package,catalog,audio-asset}.v1.json` per `docs/11`
  - Tests: `pipeline/tests/test_schemas.py` (each schema validates its example and rejects a mutated example)
  - _Requirements: 7.3_
- [ ] 0.1.4 [HUMAN] Hand-count the organisations in EPA-HQ-OPP-2023-0270-0035 and correct docs/01 C-6 if needed
  - Done when: docs/01 C-6 has a verified count and date
- [ ] 0.1.5 Hook dispatcher + engine-tests-on-save hook
  - Files: `scripts/kiro_hook.py` (reads STDIN JSON; subcommands `tests-engine`, `provenance`, `g1-regression`, `gate`; appends `{ts, hook, exit}` to `docs/kiro-evidence/hook-runs.log`), `.kiro/hooks/matcher-tests-on-save.json` (exact JSON in `docs/17` §4)
  - Tests: `pipeline/tests/test_kiro_hook.py` (dispatcher exit codes; log line format)
  - Done when: saving a file under `pipeline/ev_pipeline/match/` in Kiro produces a log line
  - _Requirements: 17.2_
- [ ] 0.1.6 PreTaskExec payload capture, then gate hook
  - Step 1: temporary hook that writes STDIN to `docs/kiro-evidence/pretask-payload.json`; run any task once; inspect the field holding the task identifier
  - Step 2: `.kiro/hooks/gate-before-task.json` (`PreTaskExec` → `python scripts/kiro_hook.py gate`). Exit 2 for task IDs ≥ 1 unless `benchmark/g1/results/g1-results.json` decision == PASS
  - Tests: `pipeline/tests/test_gate_hook.py` with the captured payload fixture (PASS / NO_GO / missing file)
  - Blocker note: if the payload has no task identifier, keep the gate as a documented manual check and record that in docs/20
  - _Requirements: 1.7_

- [ ] 0.2 PPLS client and label downloader (minimal)
  - Files: `pipeline/ev_pipeline/ppls/{client.py,schema.py}`, `pipeline/ev_pipeline/labels/download.py`, fixture `pipeline/tests/fixtures/ppls_352-384.json` (recorded live once, with fetch date)
  - Behaviour: `docs/08` §2–5 (validation rules, ≤ 1 req/s, retries, no 404 retry, URL only from `pdffile`)
  - Tests: IT-PPLS-01, IT-PPLS-02, IT-LABEL-01, UT-ALIAS-01 (transport mocked except the one recorded fixture)
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1_

- [ ] 0.3 [HUMAN + tool] Select and freeze the G1 corpus
  - Files: `benchmark/g1/corpus/selection-log.md`, `benchmark/g1/corpus/manifest.json`, `benchmark/g1/corpus/pdfs/*.pdf`
  - Procedure: `docs/16` §2 (seed 20261126; ≥ 10 Danger/Warning on label; ≥ 8 registrants; include `000100-01295-20250703` and `089432-00001-20250821`)
  - Tests: `benchmark/g1/tests/test_manifest.py` (20 entries, hashes match files, constraints satisfied)
  - Done when: the manifest is committed **before** any gold file exists (git history proves order)
  - _Requirements: 1.1_

- [ ] 0.4 Guide corpus
- [ ] 0.4.1 Ingest the STGPL tables
  - Files: `pipeline/ev_pipeline/guide/ingest.py`, `data/guide/STGPL-2e-2024-12/{source.json,entries.json,templates.json,verification.json,ingest-report.md}`
  - Behaviour: `docs/10` §2.1–2.6; all entries start as NEEDS_MANUAL
  - Tests: IT-GUIDE-01 (entry count and hashes reproducible), unit tests on quote pairing and count mismatch → NEEDS_MANUAL
  - _Requirements: 4.1, 4.2, 4.4_
- [ ] 0.4.2 Verification CLI and index
  - Files: `pipeline/ev_pipeline/guide/verify.py`, `pipeline/ev_pipeline/guide/index.py`
  - Tests: index contains only VERIFIED entries; AMBIGUOUS_IN_GUIDE keys never returned
  - _Requirements: 4.3, 4.4, 4.5_
- [ ] 0.4.3 [HUMAN: ES + SAF] Verify every guide entry (visual, numerals, negation checks)
  - Done when: `verification.json` has no NEEDS_MANUAL entries left among sections 6.1–6.10, or the remaining ones are documented as excluded
  - _Requirements: 4.3_
- [ ] 0.4.4 List template candidates (all inactive) in `templates.json` with proposed slot types; no instantiation rules are approved in Phase 0 unless the ES + SAF reviewers sign off
  - _Requirements: 4.5_

- [ ] 0.5 Normalization
  - Files: `pipeline/ev_pipeline/match/normalize.py`
  - Tests: UT-NORM-01/02, PBT-NORM-01/02/03 (`pipeline/tests/properties/test_normalize.py`)
  - _Requirements: 6.5, 6.9_

- [ ] 0.6 PDF extraction and page classification
  - Files: `pipeline/ev_pipeline/pdf/{extract.py,classify.py}`
  - Tests: on the 20 corpus PDFs, every page is classified; letter pages are detected on stamped labels; FI-06 timeout path
  - _Requirements: 5.1, 5.2, 5.6_

- [ ] 0.7 Sections and statement segmentation
  - Files: `pipeline/ev_pipeline/segment/{sections.py,blocks.py,statements.py}`
  - Tests: PBT-SEG-01; fixtures for the T6 hard cases (bullet glyph "y"; product-specific first-aid lines); list header and route links; UNPARSED emitted, not dropped
  - _Requirements: 5.3, 5.4, 5.5_

- [ ] 0.8 Matcher: exact + span + guards + audit (templates disabled)
  - Files: `pipeline/ev_pipeline/match/{index.py,engine.py,guards.py,audit.py}`
  - Tests: UT-MATCH-01..06, UT-PPE-01, UT-ROUTE-01, PBT-MATCH-01..05 (Spanish loaded from the corpus, never literals). Property tests are named by ID (e.g. `test_PBT_MATCH_02_…`), cite design properties P4–P8, and save shrunk counterexamples to `pipeline/tests/regressions/`
  - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9, 7.1, 17.3_

- [ ] 0.9 [HUMAN] Gold annotation
  - Files: `benchmark/g1/ANNOTATION-GUIDE.md` (written first), `benchmark/g1/gold/{labelFileId}.jsonl` ×20, `benchmark/g1/gold/review-log.md`, `benchmark/g1/gold/agreement.json`
  - Procedure: `docs/16` §3–4. Annotator A does all 20; reviewer B re-annotates ≥ 20% (seeded); disagreements are logged
  - Done when: all 20 gold files validate against the gold schema; agreement is reported
  - _Requirements: 1.2_

- [ ] 0.10 Benchmark runner
  - Files: `benchmark/g1/run.py` (wired to `ev bench g1`), `benchmark/g1/metrics.py`
  - Tests: synthetic gold/system pairs with known metric values; bootstrap seeded and reproducible; decision rule per `docs/16` §8 including INCOMPLETE
  - _Requirements: 1.2, 1.3, 1.4, 1.5, 1.6_

- [ ] 0.11 Run G1 and audit [HUMAN audit]
  - Run `ev bench g1`. A human audits **every** accepted match into `benchmark/g1/audit/audit.jsonl` (`docs/16` §6). Fixes go through bugfix specs and re-runs; corpus and gold stay frozen
  - _Requirements: 1.4, 1.5, 1.6_

- [ ] 0.12 Publish the G1 decision
  - Files: `benchmark/g1/results/{g1-results.json,g1-report.md,baseline.json (PASS only)}`; update README gate table, docs/00 §9, docs/20 DEC-001
  - Done when: the decision is PASS, NO_GO, or INCOMPLETE with real numbers. **If NO_GO: stop. Do not start Phase 1.**
  - _Requirements: 1.6, 1.7_

## Phase 1: EPA data engine (after G1 PASS)

- [ ] 1.1 Alias map and multi-item handling, including collisions; fixtures from V8 and V12
  - Tests: UT-ALIAS-01/02, IT-ALIAS-01
  - _Requirements: 3.1, 3.2, 3.3_
- [ ] 1.2 Snapshot manifest and dataset versioning (`docs/08` §6)
  - Tests: manifest schema; re-fetch creates a new version and never mutates an old one
  - _Requirements: 2.5_
- [ ] 1.3 Label-version listing and `ev refresh` report
  - Tests: newer `pdffile` detected from a modified fixture
  - _Requirements: 2.6, 9.1_
- [ ] 1.4 Politeness and retry tests with mocked transport (429, 503, timeout, 404)
  - _Requirements: 2.4_

## Phase 2: Deterministic matching engine completion

- [ ] 2.1 Template engine (verified templates only)
  - Tests: PBT-TPL-01/02. Templates stay off unless verified
  - _Requirements: 6.3, 4.5_
- [ ] 2.2 Package builder and validators
  - Files: `pipeline/ev_pipeline/package/{build.py,validate.py,canonical.py}`
  - Tests: UT-PKG-01, UT-REI-01, PBT-PKG-01/02, PBT-SER-01, PBT-REI-01
  - _Requirements: 7.2, 7.3, 7.5, 11.2_
- [ ] 2.3 Catalog index builder (`catalog.v1` incl. aliases, versions, coverage)
  - _Requirements: 3.1, 10.6_
- [ ] 2.4 Determinism check REG-DET-01
  - _Requirements: 7.4_
- [ ] 2.5 Regression command `ev bench g1 --regression` vs `baseline.json`
  - _Requirements: 1.4_

## Phase 3: Worker PWA

- [ ] 3.1 App scaffold
  - Files: `app/` with Vite + Preact + TS strict; hash router; `src/i18n/{es,en}.json`; CSP meta; limitations screen shell
  - Tests: vitest smoke; eslint; tsc
  - _Requirements: 15.3, 16.1, 16.3_
- [ ] 3.2 RegNoService + manual entry screen
  - Tests: UT-REG-01..06 (TS port), PBT-REG-01
  - _Requirements: 8.1, 8.2_
- [ ] 3.3 CatalogService load/resolve/search from the built catalog
  - Tests: alias resolution; multi-match; accent-insensitive search
  - _Requirements: 3.2, 3.3, 12.3_
- [ ] 3.4 Product screen: IdentityHeader, version selection with confirmation, CoverageBanner, StalenessBanner
  - Tests: E2E-05
  - _Requirements: 3.4, 3.5, 9.1–9.4, 10.6_
- [ ] 3.5 Sections, StatementCard, RenderGuard
  - Tests: UT-RENDER-01/02, PBT-RENDER-01, E2E-08
  - _Requirements: 10.1–10.4_
- [ ] 3.6 Source screen
  - Tests: E2E-09
  - _Requirements: 10.5_
- [ ] 3.7 Agricultural Use section rendering with the reviewed static line
  - **Blocked until DEC-006 copy review**
  - _Requirements: 11.1, 11.2_
- [ ] 3.8 Not-available screens and limitations screen
  - Tests: E2E-14
  - _Requirements: 12.4, 15.4_
- [ ] 3.9 Camera + tesseract.js OCR + confirmation screen
  - Tests: UT-OCR-01..04, E2E-03, FI-04
  - _Requirements: 8.3, 8.4, 8.5, 16.2_
- [ ] 3.10 Playwright E2E suite with `*.epa.gov` blocked
  - Tests: E2E-01..14, E2E-NET
  - _Requirements: 10.1, 16.1_

## Phase 4: Offline and audio

- [ ] 4.1 Service worker precache, update banner, cache versioning
  - Tests: OFF-08 (emulated)
  - _Requirements: 12.3_
- [ ] 4.2 PackageStore atomic save/remove/list + `storage.persist()`
  - Tests: OFF-04, FI-01, FI-03
  - _Requirements: 12.1, 12.2, 12.5_
- [ ] 4.3 Offline search and staleness on device
  - Tests: OFF-03
  - _Requirements: 12.3, 9.4_
- [ ] 4.4 [HUMAN] Device matrix OFF-01..08 on ≥ 2 real devices
  - Record evidence; set GATE-002 in docs/20
  - _Requirements: 12.3_
- [ ] 4.5 Audio engine decision (DEC-003) and build
  - Files: `pipeline/ev_pipeline/audio/build.py`, `app/public/audio/`, `audio-manifest.json`
  - Tests: AUD-02, AUD-03
  - _Requirements: 13.1_
- [ ] 4.6 [HUMAN: ES] Audio intelligibility review → GATE-003; then AudioService and play controls
  - Tests: AUD-01, AUD-04
  - _Requirements: 13.2, 13.3_
- [ ] 4.7 Accessibility pass
  - Tests: A11Y-01..06
  - _Requirements: 15.1, 15.2_

## Phase 5: Employer companion workflow (only after Phase 4 exits)

- [ ] 5.1 Printable bilingual reference sheet
  - Tests: E2E-15
  - _Requirements: 14.1, 11.3_
- [ ] 5.2 QR companion card (separate from the warning sign; SAF review per DEC-007)
  - _Requirements: 14.2, 11.3, 16.4_
- [ ] 5.3 Preload list link and confirmation flow
  - _Requirements: 14.3, 16.4_

## Phase 6: Kiro integration, CI, deployment, submission

- [ ] 6.1 Provenance hook (`PostFileSave` on app/src and data/products) + Stop safety-review agent hook (`docs/17` §4)
  - _Requirements: 17.2_
- [ ] 6.2 G1 regression `PostTaskExec` hook
  - _Requirements: 17.2, 1.4_
- [ ] 6.3 MCP servers `ev-ppls` and `ev-guide` + `.kiro/settings/mcp.json`
  - Tests: tool contract tests; `match_dry_run` equals engine output
  - _Requirements: 17.4_
- [ ] 6.4 Kiro Power `power/etiqueta-viva-labels/`
  - First verify the `plugin.json` fields against current Kiro docs
  - _Requirements: 17.1_
- [ ] 6.5 CI workflows per `docs/18` §2
  - _Requirements: 7.4, 17.1_
- [ ] 6.6 Deploy (DEC-011)
  - Verify E2E-NET against the deployed URL
  - _Requirements: 16.1_
- [ ] 6.7 (stretch) Crew App freshness helper in a separate repo; no REI (DEC-009)
  - _Requirements: 11.2_
- [ ] 6.8 Kiro write-up (`docs/kiro-writeup.md`), README gate table update, 3-minute video per `docs/19`, submission checklist complete
  - _Requirements: 17.1_
