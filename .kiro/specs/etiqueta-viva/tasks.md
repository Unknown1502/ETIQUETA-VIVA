# Implementation Plan

Rules for every task:
- A task is complete only when its listed tests exist and pass, and its completion criteria are met.
- Requirement numbers refer to `requirements.md`; IDs in brackets refer to `docs/02`.
- Apply capability-specific gates from ADR-001. G1 blocks Guide-derived worker publication and Guide release claims while it is not PASS; it does not block independent ingestion, identity, PDF provenance, English-only UI, review infrastructure, offline integrity or employer tooling.
- Tasks marked **[HUMAN]** need a person. Kiro must not complete them by itself.

## 2026-11-27 execution slices (principal-engineer directive)

These slices govern the current production-oriented implementation. The historical Phase 0–6 plan remains below as provenance; conflicting global-gate wording there is superseded by ADR-001.

| Slice | Capability gate | Dependencies | Completion evidence |
|---|---|---|---|
| P0 Baseline and preservation | none | none | `BASELINE.md`, `REPOSITORY-MAP.md`, `TECHNICAL-DEBT.md`; backup hash; baseline commands read |
| P1 Policy reconciliation | PO directive; no safety gate is marked PASS | P0 | ADR-001..003, steering/spec/hook tests; G1 integrity and threshold tests |
| P2 EPA vertical slice | identity/document correctness | P1 | live PPLS lookup, exact validated label URL/download/hash, explicit ambiguity/error tests, source record |
| P3 PDF/provenance | extraction integrity | P2 | deterministic extraction report, page/span provenance, parser-failure visibility, OCR-required state |
| P4 Source resolution | source-specific human gates; Guide publication also needs G1 PASS | P1, P3 | required status taxonomy, deterministic resolver, negative tests, separate metrics; no unapproved Spanish |
| P5 Worker TypeScript/Preact migration | P4 package contract | P1, P4 | Vite production build, strict `tsc`, Vitest, Playwright search→confirm→read→source journey |
| P6 Offline | package/document integrity; GATE-002 for claims only | P5 | idb atomic storage, service worker, desktop offline reload E2E; real device remains [HUMAN] |
| P7 Employer | worker identity/package contract | P5 | product list, print page, verified QR round trip, posting disclaimer; no REI |
| P8 Security/reliability | role/approval gates | P4 | migrations, auth/RBAC, separation of duties, audit immutability, backup/restore, threat review |
| P9 Integration/release evidence | all relevant gates | P2–P8 | actual services/build/browser run; final reports; exact blockers; no unsupported release claim |

Human-only completion remains PENDING: Guide verification, G1 gold/adjudication/audit/PASS, official-label association confirmation, translator qualifications/approvals/adjudication, native Spanish UI review, audio approval, device airplane-mode matrix and any gate PASS.

## Dependencies and completion conditions

Default completion condition for every task: the tests it lists exist, were run, exit 0, and the exit status was read (not assumed); the `task-completion-checks` hook output was reviewed; and the evidence (command, exit code, file path) is stated when the checkbox is ticked. Tasks marked **[HUMAN]** are ticked only by a person.

| Task | Depends on | Done when (evidence) |
|---|---|---|
| 0.0 | none | Analyze Requirements run in Kiro IDE; findings committed under `docs/kiro-evidence/` |
| 0.1.1 | none | `python -m ev_pipeline.cli --help` exit 0 lists all subcommands; `test_cli_smoke.py` passes |
| 0.1.2 | 0.1.1 | `git check-ignore -q .kiro` returns non-zero; hygiene test passes |
| 0.1.3 | 0.1.1 | each schema validates its example and rejects a mutated one |
| 0.1.4 | none | [HUMAN] docs/01 C-6 holds a dated, hand-verified count |
| 0.1.5 | 0.1.1 | hook scripts and tests exist (**done in config session**); saving a file under `pipeline/ev_pipeline/match/` in Kiro produces an IDE-triggered line (`"stdin": true`) in `hook-runs.log` (**not yet observed**) |
| 0.1.6 | 0.1.5 | a real `PreTaskExec` payload is captured in `docs/kiro-evidence/payloads/gate.json` and the gate's task-number extraction is confirmed or fixed against it |
| 0.2 | 0.1.1 | IT-PPLS-01/02, IT-LABEL-01, UT-ALIAS-01 pass with mocked transport; one live fixture recorded with date |
| 0.3 | 0.2 | manifest has 20 entries; hashes match files; diversity constraints hold; manifest committed before any gold file |
| 0.4.1 | 0.1.1 | `entries.json`, `templates.json`, `ingest-report.md` reproducible; IT-GUIDE-01 passes; all entries `NEEDS_MANUAL` |
| 0.4.2 | 0.4.1 | index contains only VERIFIED entries; AMBIGUOUS keys never returned |
| 0.4.3 | 0.4.1 | [HUMAN: ES + SAF] no `NEEDS_MANUAL` left in 6.1–6.10, or exclusions documented |
| 0.4.4 | 0.4.1 | templates listed, all inactive |
| 0.5 | 0.1.1 | UT-NORM-01/02, PBT-NORM-01/02/03 pass |
| 0.6 | 0.2, 0.3 | all pages of the 20 corpus PDFs classified; letter pages detected; FI-06 passes |
| 0.7 | 0.5, 0.6 | PBT-SEG-01 passes; hard-case fixtures pass; `UNPARSED` emitted, not dropped |
| 0.8 | 0.4.2, 0.5, 0.7 | UT-MATCH-01..06, UT-PPE-01, UT-ROUTE-01, PBT-MATCH-01..05 pass; `negation-safety-on-save` hook passes (negation tests exist) |
| 0.9 | 0.3 | [HUMAN] 20 gold files validate; agreement reported; written before the annotator sees matcher output |
| 0.10 | 0.5 | synthetic-metric tests pass; bootstrap reproducible; decision rule incl. INCOMPLETE tested |
| 0.11 | 0.8, 0.9, 0.10 | [HUMAN audit] every accepted match has a verdict in `audit.jsonl` |
| 0.12 | 0.11 | `g1-results.json` holds PASS, NO_GO, or INCOMPLETE with real numbers; README, docs/00 §9 and docs/20 updated; `g1-results-integrity-on-save` passes |
| 1.1–1.4 | P1 policy reconciliation; identity/document gate | listed tests pass |
| 2.1–2.5 | P1; Guide worker publication inside 2.1/2.2 requires G1 PASS; 2.2 needs 2.1; 2.5 needs a G1 baseline | listed tests pass; REG-DET-01 identical hashes |
| 3.1–3.10 | P1 and package contract; any Guide-derived worker display requires G1 PASS; 3.5 needs 3.1/2.2; 3.7 needs DEC-006 review; 3.10 needs 3.2–3.9 | listed tests pass; E2E run with `*.epa.gov` blocked |
| 4.1–4.7 | Phase 3 complete; 4.4 needs two real devices; 4.6 needs 4.5 | OFF/AUD/A11Y tests pass; 4.4 and 4.6 are [HUMAN] with evidence |
| 5.1–5.3 | Phase 4 exit | E2E-15; SAF review per DEC-007 |
| 6.1–6.8 | Phases 0–4 complete (6.7 only after GATE-002) | listed tests pass; write-up distinguishes imported from Kiro-generated work (DEC-018) |

## Phase 0: G1 coverage gate (no UI)

- [ ] 0.0 [HUMAN] Run Kiro's **Analyze Requirements** on this spec in the IDE and commit the findings
  - Files: `docs/kiro-evidence/analyze-requirements-<date>.md`
  - Done when: findings are recorded; each accepted finding is applied to `requirements.md` with a DEC reference if scope changes
  - Note: this cannot be done by editing files; it is an IDE action
  - _Requirements: 17.1_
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
- [ ] 0.1.5 Hook dispatcher and save hooks
  - Status: scripts, hook files and tests written in the Kiro configuration session. Not ticked, because IDE-triggered firing has not been observed.
  - Files: `scripts/kiro_hook.py`, `scripts/kiro_checks.py`, `.kiro/hooks/{engine-tests-on-save,guide-provenance-on-save,spanish-literal-guard-on-save,g1-results-integrity-on-save,after-task-checks,stop-safety-scan}.json`
  - Tests: `pipeline/tests/test_kiro_hook.py` (33 tests passed on 2026-12 configuration session: checks, matchers, dispatcher coverage)
  - Done when: in a **new** Kiro session, an agent edit to a file under `pipeline/ev_pipeline/match/` appends a line with `"stdin": true` to `docs/kiro-evidence/hook-runs.log`
  - _Requirements: 17.2_
- [ ] 0.1.6 PreTaskExec payload capture, then confirm the gate hook
  - Status: `.kiro/hooks/gate-before-task.json` exists. It captures the first real payload to `docs/kiro-evidence/payloads/gate.json` and blocks (exit 2) Phase ≥ 1 tasks unless the decision is PASS. It looks for a task number under payload keys containing "task". The real payload format is **unverified**. If no number is found it does not enforce, prints `GATE_NOT_ENFORCED`, and logs `skipped`.
  - Step 1: run any spec task once in Kiro; inspect `payloads/gate.json`
  - Step 2: if the task number is not found, fix `_task_phase_numbers` in `scripts/kiro_checks.py` against the real payload and add it as a test fixture
  - Tests: gate cases in `pipeline/tests/test_kiro_hook.py` use synthetic payloads. Add the captured real payload as a fixture.
  - Blocker note: if the payload has no task identifier, keep the gate as a documented manual check (steering `implementation-workflow.md` already requires it) and record that in docs/20
  - _Requirements: 1.7_

- [x] 0.2 PPLS client and label downloader (minimal)
  - Evidence: `pipeline/tests/test_ppls.py` (live fixture `ppls_352-384.json` with `.meta.json` hash; schema drift, retries incl. truncated bodies, 404 no-retry, rate limit, URL only from `pdffile`, PDF checks). Full suite 196 passed, 1 skipped.
  - Note: UT-ALIAS-01 only checks alias *inputs* in the fixture; the alias map itself is task 1.1.
  - Files: `pipeline/ev_pipeline/ppls/{client.py,schema.py}`, `pipeline/ev_pipeline/labels/download.py`, fixture `pipeline/tests/fixtures/ppls_352-384.json` (recorded live once, with fetch date)
  - Behaviour: `docs/08` §2–5 (validation rules, ≤ 1 req/s, retries, no 404 retry, URL only from `pdffile`)
  - Tests: IT-PPLS-01, IT-PPLS-02, IT-LABEL-01, UT-ALIAS-01 (transport mocked except the one recorded fixture)
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 3.1_

- [ ] 0.3 [HUMAN + tool] Select and freeze the G1 corpus
  - Update: **frozen with integrity checks.** `benchmark/g1/corpus/FROZEN.json` (+ `FROZEN.sha256`, `skipped-candidates.json`) records per-file SHA-256, EPA source URLs derived only from `pdffile`, registration numbers, acceptance dates, the seed, and all 11 skipped candidates with reasons. `python benchmark/g1/freeze.py check --seed` verifies hashes, detects added or removed files, and re-derives the seeded candidate order from the stored RUP report (matches the log). `test_g1_freeze.py` passes. Still pending: PO sign-off; the folder is not under git.
  - Status: tool part done. 20 labels selected from EPA's RUP report with seed 20261126, `manifest.json` (15 DANGER/WARNING, all diversity constraints true, both known-hard labels included) and `selection-log.md` (every skip has a reason). Manifest tests pass. **Pending: PO review, and a commit: this directory is not under git, so "manifest committed before gold" is evidenced only by file times and the absence of any gold file.** Deviation recorded in the log: at most 3 labels per registrant.
  - Files: `benchmark/g1/corpus/selection-log.md`, `benchmark/g1/corpus/manifest.json`, `benchmark/g1/corpus/pdfs/*.pdf`
  - Procedure: `docs/16` §2 (seed 20261126; ≥ 10 Danger/Warning on label; ≥ 8 registrants; include `000100-01295-20250703` and `089432-00001-20250821`)
  - Tests: `benchmark/g1/tests/test_manifest.py` (20 entries, hashes match files, constraints satisfied)
  - Done when: the manifest is committed **before** any gold file exists (git history proves order)
  - _Requirements: 1.1_

- [ ] 0.4 Guide corpus
- [x] 0.4.1 Ingest the STGPL tables
  - Evidence: `data/guide/STGPL-2e-2024-12/` holds 264 entries (209 paired cleanly, 55 flagged, 1 template candidate), all NEEDS_MANUAL; `test_guide.py` passes (hashes reproducible, flagged entries never indexable).
  - Files: `pipeline/ev_pipeline/guide/ingest.py`, `data/guide/STGPL-2e-2024-12/{source.json,entries.json,templates.json,verification.json,ingest-report.md}`
  - Behaviour: `docs/10` §2.1–2.6; all entries start as NEEDS_MANUAL
  - Tests: IT-GUIDE-01 (entry count and hashes reproducible), unit tests on quote pairing and count mismatch → NEEDS_MANUAL
  - _Requirements: 4.1, 4.2, 4.4_
- [x] 0.4.2 Verification CLI and index
  - Evidence: `guide/index.py` (via `match/index.py`), `guide/verify.py` (role-gated, refuses flagged pairings), `verification-worksheet.md` generated; tests pass. No command line wrapper for `apply_verification` yet.
  - Files: `pipeline/ev_pipeline/guide/verify.py`, `pipeline/ev_pipeline/guide/index.py`
  - Tests: index contains only VERIFIED entries; AMBIGUOUS_IN_GUIDE keys never returned
  - _Requirements: 4.3, 4.4, 4.5_
- [ ] 0.4.3 [HUMAN: ES + SAF] Verify every guide entry (visual, numerals, negation checks)
  - Status: **PENDING (human): 0 of 264 verified.** Workflow built and tested: `data/guide/STGPL-2e-2024-12/verification/guide-verification-{clean,flagged}.csv` (209 + 55 rows, reviewer columns blank) and `annotate.py guide-import`. Decisions are append-only in `verification.json` and survive guide rebuilds only while the extracted text is unchanged. See `reports/g1/GUIDE-VERIFICATION-STATUS.md`.
  - Done when: `verification.json` has no NEEDS_MANUAL entries left among sections 6.1–6.10, or the remaining ones are documented as excluded
  - _Requirements: 4.3_
- [ ] 0.4.4 List template candidates (all inactive) in `templates.json` with proposed slot types; no instantiation rules are approved in Phase 0 unless the ES + SAF reviewers sign off
  - _Requirements: 4.5_

- [x] 0.5 Normalization
  - Evidence: `test_normalize.py` (UT-NORM-01/02, PBT-NORM-01/02/03 with Hypothesis, 500 examples each) passes.
  - Files: `pipeline/ev_pipeline/match/normalize.py`
  - Tests: UT-NORM-01/02, PBT-NORM-01/02/03 (`pipeline/tests/properties/test_normalize.py`)
  - _Requirements: 6.5, 6.9_

- [ ] 0.6 PDF extraction and page classification
  - Status: `pdf/extract.py` and `classify.py` work on all 20 corpus PDFs (benchmark processed all 20). **Missing: the 120 s subprocess timeout and FI-06 test; no per-page classification test over the corpus.** Not ticked.
  - Files: `pipeline/ev_pipeline/pdf/{extract.py,classify.py}`
  - Tests: on the 20 corpus PDFs, every page is classified; letter pages are detected on stamped labels; FI-06 timeout path
  - _Requirements: 5.1, 5.2, 5.6_

- [ ] 0.7 Sections and statement segmentation
  - Status: `segment/{sections,statements}.py` work on all 20 labels, with unit tests (`test_segment.py`, `test_sections.py`). **Missing: PBT-SEG-01 completeness property, separate `blocks.py`, tables with route in a left cell beyond the patterns seen so far. Known weaknesses: section end is not detected on booklets (text after a section can be swept into it); small-caps and merged-word extraction defects lose some matches (safe direction).** Not ticked.
  - Files: `pipeline/ev_pipeline/segment/{sections.py,blocks.py,statements.py}`
  - Tests: PBT-SEG-01; fixtures for the T6 hard cases (bullet glyph "y"; product-specific first-aid lines); list header and route links; UNPARSED emitted, not dropped
  - _Requirements: 5.3, 5.4, 5.5_

- [ ] 0.8 Matcher: exact + span + guards + audit (templates disabled)
  - Status: `match/{normalize,index,engine}.py` implemented with guards G-VER/AMB/NEG/NUM/UNIT/ROUTE/SCOPE; `test_matcher.py` and `test_negation_corpus.py` (negation, number, substring, route, ambiguity, determinism, run against the real guide with entries marked verified **in memory only**) pass. **Missing: G-PPE and UT-PPE-01, a separate `guards.py`/`audit.py`, the `mypy --strict` run.** Not ticked.
  - Files: `pipeline/ev_pipeline/match/{index.py,engine.py,guards.py,audit.py}`
  - Tests: UT-MATCH-01..06, UT-PPE-01, UT-ROUTE-01, PBT-MATCH-01..05 (Spanish loaded from the corpus, never literals). Property tests are named by ID (e.g. `test_PBT_MATCH_02_…`), cite design properties P4–P8, and save shrunk counterexamples to `pipeline/tests/regressions/`
  - _Requirements: 6.1, 6.2, 6.4, 6.5, 6.6, 6.7, 6.8, 6.9, 7.1, 17.3_

- [ ] 0.9 [HUMAN] Gold annotation
  - Status: **PENDING (human).** Protocol (`ANNOTATION-GUIDE.md`, `HUMAN-WORKFLOW.md`), 20 empty reviewer-A packages, 4 empty reviewer-B packages (seeded stratified selection), submission freezing with attestation, adjudication sheet, agreement metrics (raw, Cohen's kappa, boundary Jaccard/Dice) and `validate.py` are built and tested (`test_annotation.py`). 0 statement rows, 0 page statuses and 0 gold files exist. See `reports/g1/GOLD-ANNOTATION-STATUS.md`.
  - Files: `benchmark/g1/ANNOTATION-GUIDE.md` (written first), `benchmark/g1/gold/{labelFileId}.jsonl` ×20, `benchmark/g1/gold/review-log.md`, `benchmark/g1/gold/agreement.json`
  - Procedure: `docs/16` §3–4. Annotator A does all 20; reviewer B re-annotates ≥ 20% (seeded); disagreements are logged
  - Done when: all 20 gold files validate against the gold schema; agreement is reported
  - _Requirements: 1.2_

- [ ] 0.9a Three-label feasibility pilot (not part of G1; precedes the full annotation)
  - Status: machine analysis **done**, human work **PENDING**. `reports/g1/pilot/` (selection rule applied: `042750-00157-20250303`; segmentation-independent ceiling analysis; pilot guide sheet of 54 candidate entries; metric code for A-I that stays null until humans submit). Machine indicator **NOT SUPPORTIVE**: most generous pooled ceiling about 30% (core) / 21% (all sections). Not a G1 result; the 60% threshold and the 20-label corpus are unchanged. `test_pilot.py` passes.
- [x] 0.10 Benchmark runner
  - Evidence: `benchmark/g1/{run.py,metrics.py}` wired to `ev bench g1`; `test_g1_metrics.py` (known-value metrics, denominator includes parser misses, decision rule incl. INCOMPLETE, seeded bootstrap) and `test_g1_run.py` pass. A real run over all 20 labels produced `g1-results.json` with decision INCOMPLETE (exit 0, 84-94 s, offline).
  - Files: `benchmark/g1/run.py` (wired to `ev bench g1`), `benchmark/g1/metrics.py`
  - Tests: synthetic gold/system pairs with known metric values; bootstrap seeded and reproducible; decision rule per `docs/16` §8 including INCOMPLETE
  - _Requirements: 1.2, 1.3, 1.4, 1.5, 1.6_

- [ ] 0.11 Run G1 and audit [HUMAN audit]
  - Status: **PENDING.** The run happened without gold. There is nothing to audit because the strict index is empty (0 of 264 guide entries VERIFIED), so 0 matches were accepted. The audit workflow (`audit.py export/import`, two-person rule, run-bound worksheet) is built and tested.
  - Run `ev bench g1`. A human audits **every** accepted match into `benchmark/g1/audit/audit.jsonl` (`docs/16` §6). Fixes go through bugfix specs and re-runs; corpus and gold stay frozen
  - _Requirements: 1.4, 1.5, 1.6_

- [ ] 0.12 Publish the G1 decision
  - Status: recorded as **INCOMPLETE** (not PASS, not NO_GO) in `benchmark/g1/results/` and `reports/g1/FINAL-G1-{REPORT.md,RESULTS.json}`. Coverage is NOT COMPUTABLE (null, not 0) because required human work is incomplete. README gate table and docs/00 §9 and DEC-001 updated with this. The final decision needs gold, guide verification and audit.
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

- [ ] 6.1 Extend the provenance hook to built packages (`data/products/**`: every `esText` is in the verified corpus) once package output exists
  - Note: the Stop-time scan (`stop-safety-scan`, command form, not an agent prompt) and the guide provenance hook already exist from the configuration session
  - _Requirements: 17.2_
- [ ] 6.2 Confirm the G1 regression `PostTaskExec` hook runs a real benchmark once gold and `baseline.json` exist
  - Note: `g1-regression-after-task` exists and reports SKIPPED until then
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
