# Next release blockers: test isolation and production build recovery

- **Date:** 2026-11-27
- **Scope:** Tasks 1–5 of the "test isolation + production build recovery" instruction, plus reconciliation of the execution-precision addendum.
- **Status:** a real-source integration and build-recovery milestone. It is **not** G1 PASS, not release approval, and not a deployment.
- **G1:** `INCOMPLETE` (`benchmark/g1/results/g1-results.json`, unchanged, SHA-256 `4bb19901…be745`).
- **Catalog:** not rebuilt. No Spanish association was approved. The frozen G1 corpus was not modified.

## M1 Python validation: PASS (latest result)

| Run | When | Exit | Passed | Failed | Skipped | Notes |
|---|---|---:|---:|---:|---:|---|
| Full suite, first run (history, §6) | 2026-11-27, before the fixes | 1 | 752 | 2 | 1 | Failures: `test_a_newer_submission_supersedes_and_a_rejection_needs_a_reason` (request-ID collision, HTTP 500, real service defect) and `test_a_version_1_database_is_upgraded_in_place` (`NameError: app`, assertion misplaced by my own edit) |
| Service files only, after both fixes | 2026-11-27, after the fixes | 0 | 66 | 0 | 0 | `test_service_workflow.py` + `test_service_security.py`; not a full-suite result |
| **Full suite, final M1 validation** | **2026-11-27 20:41 IST** | **0** | **754** | **0** | **1** | 755 tests collected, 0 errors, 71.8 s. Command: `set PYTHONPATH=pipeline&& python -m pytest pipeline/tests -q -rfE -p no:pytest_ethereum -p no:cacheprovider --junitxml=…\m1_full_junit.xml`. Counts are from the JUnit report; exit code from `evtmp\m1_full_exit.txt` |

- **Skipped test:** `tests/test_matcher.py::test_corpus_exact_roundtrip_for_verified_entries`. Skip reason recorded by pytest: "no VERIFIED guide entries exist (human verification pending)". It stays skipped until a human verifies Guide entries. Making it run by marking entries VERIFIED is a human-only action.
- The session guard (`pipeline/tests/conftest.py`) reported no change to protected production data during the final run.
- **M1 PASS is not G1 PASS.** M1 means the Python test suite passes. The G1 Guide-coverage gate is still **`INCOMPLETE`**: 0 of 264 Guide entries verified, 0 of 20 labels annotated, no audit. The 60% threshold is unchanged.

## N1 closeout (2026-11-27)

- **Legacy `app/sw.js`: inactive, unchanged.**
  - The only code that registers it is the legacy `app/src/main.js`, and no page loads that script. `app/index.html` loads `/src/main.tsx`, which registers `./service-worker.js`.
  - `app/dist` (the deploy artifact in docs/18) contains no `sw.js`. `npm run build` now fails if `sw.js` or a reference to it reaches `app/dist`.
  - The legacy `python -m ev_pipeline.site` builder still copies `sw.js`, but no page in its output loads `main.js` or `sw.js` (new test `test_the_legacy_service_worker_cannot_be_registered_by_any_page`). It is not a supported release path.
- **Reason codes:**
  - Generic `UNAVAILABLE` no longer maps to `NOT_IN_SOURCE`. No package field records confirmed source absence, so `NOT_IN_SOURCE` is not shown today.
  - The RenderGuard now keeps canonical non-eligible statuses (`PENDING_REVIEW`, `AMBIGUOUS`, `UNAVAILABLE`, `REJECTED`, `STALE_VERSION`) instead of relabelling them `UNAVAILABLE`. It still blocks their Spanish.
- **Catalog without the service-worker runtime cache:**
  - The verified catalog persists in IndexedDB and is reused when there is no network.
  - A first launch without a connection shows "catalog not on this device yet" and disables search.
  - These are jsdom and fake-indexeddb tests, not a real-browser or device run.
- **Results:**

  | Command | Exit | Result |
  |---|---:|---|
  | `npm run build` | 0 | 7 shell-only precache entries, no problems |
  | `npm test` | 0 | 47 passed, 10 files |
  | Focused pytest (7 files) | 0 | 173 passed |

## N2: statement-level source evidence (2026-11-28)

- **Builder:** `python scripts/build_source_evidence.py` (exit 0) wrote `data/source-evidence/087290-00035-20220824/`. Manifest SHA-256 `f592a73d…7473`.
- **Method:** for all 35 accepted rows, the pdfplumber table-cell box of the English cell and of the Spanish cell, separately.
  - Each cell's text must equal the packet's verbatim text, or the box is `UNAVAILABLE`.
  - Non-table statements use the union of word boxes; that path is implemented and tested on synthetic PDFs. The current Paraquat rows are all table rows.
- **Results:**
  - 35 of 35 English boxes OK, 35 of 35 Spanish boxes OK, 0 `UNAVAILABLE`.
  - 70 crops plus 8 page images. All 78 files are re-hashed and non-empty.
  - 5 English and 5 Spanish crops had their 3 pt margin clipped, to keep words from outside the statement box out of the crop.
- **Provenance:** every occurrence points to `…-supplement-2018-08-31` (pages 41–49) and the container PDF `63e17076…9ea6`.
  - The main label (pages 1–40) and the supplement have separate IDs, dates, kinds and page ranges. Only the supplement has the approval notation.
  - Their page-content digests differ: `b129a842…` and `693d28dc…`.
  - Printed page numbers were not detected (`NOT_DETECTED`); the physical page index is recorded.
- **Restrictions:** English crops are worker-publishable. Spanish crops are restricted reviewer evidence (associations `HUMAN_REVIEW_REQUIRED`) and fail package validation in the worker view.
- **Not changed:** the catalog, G1, the packet and the review candidates are unchanged. Publishing the evidence in worker packages is N4.
- **N2 closeout, worker restrictions:**
  - Worker evidence is the English crop only. The validators reject Spanish crops and full-page images of reviewer-only (bilingual) documents.
  - The reader and the confirmation page offer no file or link for a PDF container that holds the pending 2018 supplement. For Paraquat, the main label shares that container, so it is not openable in the app.
  - Reviewer roles keep both crops, the full pages and the manifest through `/api/source-candidates/{label}/evidence…`.
- **N2 closeout, provenance:** each document records `container` (SHA-256, file name, page range, page count) and `pageContentDigest`.
  - The digest is `ev-page-content-sha256` v1, `DERIVED_SECONDARY_IDENTIFIER`, `isOriginalFileHash=false`.
  - `separateOriginalFile` is `NOT_AVAILABLE`.
  - The frozen PPLS record lists `087290-00035-20181114.pdf` as an unretrieved, unhashed candidate original for the supplement.
- **N2 closeout, preservation:** the manifest was regenerated; all 78 images are untouched, with identical hash and mtime.
- **Open for N4:**
  - The committed catalog still publishes and downloads the container PDF. The UI never offers it, but it is reachable by direct URL and on EPA's site.
  - Decide whether to drop it, or publish a labelled derived pages-1–40 file for main-label access.

## N3: registration relationships (2026-11-28)

- **Source:** the preserved PPLS record `data/source-documents/061842-00055-20250729/ppls-352-384.json` (SHA-256 `4b79b9bb…`).
  - It has `transfer_flag: Yes` and `transfer_history: [{previous_eparegno: 352-384, previous_company: CORTEVA AGRISCIENCE, LLC, transferred_date: "January 12, 2023"}]`.
  - 26 of its label files are listed under `352-384`.
- **Derived relationships:** `python scripts/build_registration_relationships.py` (exit 0) wrote `data/registration-relationships/relationships.json`. It derives typed relationships from explicit PPLS fields only.
  - Lannate (61842-55): `TRANSFER 352-384 → 61842-55`, date `2023-01-12` (`SOURCE_PROVIDED`); 1 active and 2 inactive brands.
  - Paraquat (87290-35): 3 active brands.
  - Audit: no unexplained aliases, no collisions.
- **App:** it understands `relationships` in the catalog, and any alias that no relationship explains is shown as `UNVERIFIED_ALIAS`, never as the same registration.
  - The committed catalog is unchanged, so until N4 publishes the relationships the real 352-384 search shows "related number, relationship not verified".
- **Results:**

  | Command | Exit | Result |
  |---|---:|---|
  | `npm run build` | 0 | 7 shell-only precache entries |
  | `npm test` | 0 | 59 passed, 12 files |
  | Focused pytest | 0 | 179 passed |

## N4: final catalog rebuild and end-to-end validation (2026-11-28)

- **Derived extract (DEC-027):** `python scripts/build_derived_extract.py` (exit 0) wrote `data/source-documents/087290-00035-20220824/087290-00035-20220824-main-p01-40.pdf`.
  - 40 pages, 724,611 bytes, SHA-256 `b9cd360ca20cb5c4417264f2be7dd2ab44f215c277f6f3340917a99d745d012f`, made with pypdf 6.15.0.
  - Parent: the composite, SHA-256 `63e17076…`, physical pages 1–40.
  - Each extract page has the same decoded content-stream SHA-256 as its parent page, and no page-41–49 hash occurs.
  - The composite is no longer in `app/public/data` or `app/dist`.
- **Catalog:** rebuilt once with `python scripts/build_accepted_demo.py` (exit 0). New `indexHash` `b912f656…`; the previous one was `d644fb85…`.
  - Source documents now carry `containerSha256`/`containerBytes`, `workerAccess`, `pageContentDigest` and, for the main label, `derivedExtract`.
  - The Paraquat package carries the 35 English crops and their cell boxes, and both packages carry the N3 relationships.
  - Every `bytes`/`documentBytes` field equals the size on disk.
  - Unchanged: review file, `relationships.json`, the N2 images and manifest, the packet, and G1.
- **Bug found by the E2E and fixed:** the TS package parser dropped `product.relationships`. `PackageStore` re-validates the parsed package, so every real download failed `contentHash: mismatch`.
  - Relationships are now validated, then kept verbatim.
  - Regression test: `app/tests-ts/published-data.test.ts`.
- **Results (final runs):**

  | Command | Exit | Result |
  |---|---:|---|
  | Full pytest | 0 | 798 passed, 1 skipped (no VERIFIED guide entries) |
  | `npm test` | 0 | 62 passed, 13 files |
  | `npm run build` | 0 | 7 shell-only precache entries |
  | `python app/e2e/n4_e2e.py` (Chromium against `npm run preview`) | 0 | Scenarios A–F PASS, 48 checks, 0 `*.epa.gov` requests, 9 screenshots in `docs/submission/screens/` |
  | `python scripts/verify_accepted_sources.py` | 0 | 35/35 checks |

- **Not device evidence:** offline was Chromium's emulated offline mode on a desktop. GATE-002 stays not PASS.
- **Inventory:** `reports/release/n4-output-inventory.json` lists path, bytes, raw SHA-256 and canonical SHA-256.
- **Still PENDING (human):**
  - 35 associations `HUMAN_REVIEW_REQUIRED`.
  - Native-speaker review (NFR-013) of the new Spanish UI chrome keys: `source.derived`, `source.derivedFile`, `source.parentFile`, `source.derivedAfterSave`, `source.compositeWithheld`, `source.digest`, `reader.derived`, `evidence.cropFile`, `rel.transfer.dateSource`.
  - G1 stays INCOMPLETE.

## 0. Addendum reconciliation

I checked each correction against the current steering (`.kiro/steering/*.md`), ADR-001..003, `AGENTS.md` and the spec before making changes.

| # | Correction | Existing rule it touches | Conflict? | Action in this run |
|---|---|---|---|---|
| 1 | Rename Path A status `VERIFIED_OFFICIAL_LABEL` to `HUMAN_VERIFIED_LABEL_ASSOCIATION`; keep source type `EPA_ACCEPTED_LABELING` | ADR-002 (accepted, DEC-022) names `VERIFIED_OFFICIAL_LABEL`. The name is used in `ev_pipeline.translate`, `ev_service`, the TS validator, package fixtures and tests. | No safety conflict; the new name is stricter under I9. It amends an accepted ADR, so it needs a DEC entry (architecture steering). | **Not applied.** It is a cross-module rename with a package-contract change. It falls outside the stop condition of this run. Ready to apply with a DEC entry in the Path A milestone. |
| 2 | Two separate unavailable notices | **I8** and **Rule C** require the single exact notice "Sin traducción oficial disponible en esta guía." The same notice is also fixed in `AGENTS.md` invariant 4, `product-context.md`, `kiro_checks.UNMATCHED_NOTICE` and the TS tests. | **Yes. This conflicts with a mandatory rule.** | **Not applied. Waiting for a decision.** A human must amend I8/Rule C with a DEC entry. Both new strings are Spanish UI text and also need native-speaker review (NFR-013). |
| 3 | Paraquat primary; FIRST STRIKE is a secondary rodenticide fixture; Lannate `OCR_REQUIRED` | Consistent | No | Already true. FIRST STRIKE (7173-258) is not imported. Lannate carries `extractionStatus: OCR_OR_PAGE_IMAGE_REVIEW_REQUIRED` and document `extractionState: OCR_REQUIRED`. |
| 4 | Statement crops only from real coordinates; keep the physical page index and the printed page number; otherwise show the full page | I11, data-provenance | No | **Gap found, not fixed.** See §1.6. A fix needs a package-schema change and a catalog rebuild. |
| 5 | Test-write isolation in M1 | Consistent | No | **Applied** (Task 2). |
| 6 | Keep the 2022 main label and the 2018 supplement as separate documents, with separate dates, hashes and provenance | Consistent | No | Separate IDs, dates, page ranges and notes are verified (§1.4). **"Separate hashes" is not possible with file hashes:** both are page ranges of one PPLS PDF, so they share the file SHA-256. A per-document digest needs a defined page-range hash. **Decision needed.** |
| 7 | Verify PPLS aliases; transfers must be explicit, never plain aliases | **Rule D** ("Show transfers explicitly (352-384 → 61842-55)"), I7 | No conflict with the correction. The current data **violates Rule D**. | **Defect found, not fixed.** See §1.5. A fix needs a catalog schema field, a UI change and a rebuild. |
| 8 | Lightweight, deterministic PostFileSave hooks; comprehensive checks at milestones | `implementation-workflow.md` keeps after-task hooks; `coding-and-testing-standards.md` keeps the negation hook | No | **Applied.** See §2.3. The Spanish literal guard, negation, provenance and G1-integrity hooks are unchanged. |

**Other finding: stale `AGENTS.md`.** Invariants 1 and 9 still state the pre-ADR rules: Guide-only Spanish, and a global G1 stop for Phases 1–6. The steering, which `AGENTS.md` itself says overrides it, now uses three pathways (I2) and capability gates (ADR-001). I did not edit `AGENTS.md`. **Owner decision needed.**

## 1. Task 1: accepted source data integrity

Evidence comes from `scripts/verify_accepted_sources.py`, which is new and read-only. Its output is in `C:\Users\prajw\evtmp\t1_integrity2.json`. The script exits 1 because of the two open defects in §1.5 and §1.7; every integrity check passes.

### 1.1 Current SHA-256 hashes

| File | Bytes | SHA-256 |
|---|---:|---|
| `data/review-candidates/087290-00035-20220824.json` | 46,237 | `0992554fdfce9cedc60e00eccc44a4f3f144a4a94e19f5049173c6446342e87d` |
| `reports/release/source-candidates/087290-00035-20220824/row-candidates.csv` | 18,370 | `1596271e312b4c216aed72e300d18add32dc771c93095f0fcb1e09b3b9273fd7` |
| `reports/release/source-candidates/087290-00035-20220824/metadata.json` | 2,497 | `20238d23bb7726f35b4cb47480fed9da45dc49a44b0ffee1d3a62acdd1344586` |
| `reports/release/source-candidates/087290-00035-20220824/paragraphs.csv` | 39,399 | `9285a87e3e9271a7566b430d1b9fe07e5d0bc4f575cf5a6dad3fa6f3399e7c29` |
| `benchmark/g1/corpus/pdfs/087290-00035-20220824.pdf` (frozen) | 995,406 | `63e1707609a5cc43044936082f82f7053c29995a8277634478a5913d94239ea6` |
| `benchmark/g1/corpus/manifest.json` (frozen) | 15,475 | `1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149` (equals `corpusManifestSha256` in the G1 results) |
| `benchmark/g1/results/g1-results.json` | 14,069 | `4bb19901a4766181a34cf36a762cb4acdf2edf1b58e662ccfd2a7a5e967be745` |
| `data/source-documents/061842-00055-20250729/061842-00055-20250729.pdf` | 1,457,894 | `e059bec7e83132eade0ed768e1ef76083ec5ee07b470b01e5aa3bc8fd8880add` |
| `data/source-documents/061842-00055-20250729/ppls-352-384.json` | 13,661 | `4b79b9bbcfe06d1b3d322552f869611e0e4be50c12067cb68f91ec0be0e62596` |
| `data/source-documents/061842-00055-20250729/metadata.json` | 1,401 | `df2af67c4a9c3bfa8bb66e3bff4b5d357cfee8f5d654427690f218fae2129c6a` |
| `app/public/data/index.json` | 7,616 | `355581c1e6041f6fc9f5981e63aaf03a5ae0835023fc958945a92e76ae22cbe5` (`indexHash` = recorded catalogHash `d644fb85…7d01`) |
| `app/public/data/packages/087290-00035-20220824/1e6910dc…c8c.json` | 25,453 | `0fd79f1f0dd99ae2c341ae61bcab5fc4609711c7b05815560037ce60d35ff8df` |
| `app/public/data/packages/061842-00055-20250729/7c0dbe3c…d19.json` | 3,620 | `0898ddcbce8b86655dcf294f71130f1d372e62ca7b34352b4aa731dff1a7f051` |
| `app/public/data/labels/087290-00035-20220824.pdf` | 995,406 | `63e17076…9ea6` (equals the frozen corpus copy) |
| `app/public/data/labels/061842-00055-20250729.pdf` | 1,457,894 | `e059bec7…0add` (equals the source document) |

The SHA-256 of each of the 11 packet page images is recorded in the script output.

### 1.2 Was the review-candidate file changed by the test?

- **Content: no.** The file's `integritySha256` is `1fda0509…f88482`, the exact `reviewImportHash` that the 18:52 build printed (`evtmp\accepted_build1.txt`). Recomputing the hash over the current content gives the same value. The parsed document also equals `reviewer_import(verify_packet(ROOT))` computed in memory from the packet.
- **Bytes: not provable.** Nobody recorded a byte-level hash before the 19:10 and 19:19 test rewrites. I make no claim of byte identity with the 18:52 file.
- **Exact difference from the builder's serialisation:** line endings only. The file has 857 CRLF line endings, because `Path.write_text` translates `\n` on Windows. That gives 46,237 bytes against 45,380 bytes for the LF serialisation. With CRLF converted to LF, the bytes are identical.
- **Repair:** none. The content is correct. The builder now writes LF (Task 2), so the next authorised rebuild will produce LF bytes.

### 1.3 The 35 associations

- 35 candidates, 35 unique `pairId`s and 35 unique (page, table, row) locations. Every field equals its `row-candidates.csv` row: pair ID, page, table, row, verbatim English, verbatim Spanish and `proposedBy`. Every text hash matches its text.
- 32 unique English/Spanish text pairs. Three printed rows appear twice on different panels, and each location is its own candidate:
  - `p42-T1-R03` and `p44-T1-R06`
  - `p42-T1-R06` and `p45-T1-R02`
  - `p43-T1-R01` and `p45-T1-R03`

  This is packet content, not corruption.
- All 35 are `HUMAN_REVIEW_REQUIRED`. `firstReview`, `independentReview`, `disagreement` and `adjudication` are null, and `workerDisplayEligible` is false. The CSV reviewer columns are empty.
- None of the 35 Spanish strings appears in `index.json` or in either worker package. The Paraquat package has 35 `PENDING_REVIEW` English-only statements, and their English equals the packet.

### 1.4 Source-document provenance

- Main label: `087290-00035-20220824-main-2022-08-24`, `MAIN_LABEL_FILE`, dated 2022-08-24, pages 1–40.
- Supplement: `…-supplement-2018-08-31`, `BILINGUAL_SUPPLEMENTAL_MATERIAL`, dated 2018-08-31, approval notation 2018-11-14, pages 41–49.
- All 35 candidates link to the supplement.
- Both documents share the file SHA-256 because they are one PPLS PDF (addendum item 6, decision needed).

### 1.5 Product and label identity

- **Paraquat** matches the packet metadata: name, 87290-35, `087290-00035-20220824.pdf`, accepted date 2022-08-24, SHA. The packet's three alternative brand names are not added as aliases.
- **Lannate** matches the PPLS snapshot: `61842-55`, product name, and `061842-00055-20250729.pdf` accepted July 29, 2025.
- **Defect (Rule D, addendum item 7).** The PPLS `transfer_history` records 352-384 as transferred from Corteva on January 12, 2023. The catalog stores 352-384 only as a plain alias (`aliases: ["61842-55","352-384"]`). The worker search shows `EPA 61842-55 (352-384)` and never states that this is a transfer. `app/src` has no transfer handling.
- **Release blocker.** The fix needs an explicit `transfers` field, from the PPLS snapshot, in the builder and the catalog schema. It also needs transfer wording in the identity screen (UI copy, native review) and a catalog rebuild.

### 1.6 Statement coordinates (addendum item 4)

- Every Paraquat statement has `bbox [0,0,612,792]`. I checked that all 49 pages have mediabox 612×792 with rotation 0, so the value is the true full page, not an invented coordinate. It is still not a statement span, and the package does not mark it as page-level.
- The worker UI parses `bbox` but does not draw crops from it.
- Only the physical page index is stored. Printed page numbers are not recorded.
- **Blocker for M2:** add an explicit page-level marker or a nullable bbox, plus the printed page number, to the package contract.

### 1.7 Catalog `bytes` fields

- The `labels[].bytes` values in `index.json` were computed from LF text: 24,698 and 3,480. The files on disk were written with CRLF and are 25,453 and 3,620 bytes.
- The app uses `bytes` only for its storage-quota estimate (`sync.ts:73`). Integrity checks use content hashes.
- The builder is fixed. The committed files stay as they are until the next authorised rebuild.

### 1.8 Lannate and G1

- Lannate: `complete=false`, `unreadablePages` 3–33, 0 statements, no Spanish.
- G1: decision `INCOMPLETE`. The corpus manifest hash equals the one recorded in the results.

## 2. Task 2: test isolation

### 2.1 Changes

- `ev_pipeline.release.accepted_catalog.build(root, public_data, *, review_dir)`: `review_dir` is now a required keyword, so every caller states where the reviewer import is written. All outputs are written with LF endings. I also removed unused imports and the unused `_coverage` helper.
- `scripts/build_accepted_demo.py` passes `review_dir=ROOT/"data"/"review-candidates"` explicitly. Production paths are unchanged.
- `test_static_catalog_build_does_not_need_the_live_epa_api` builds only into `tmp_path`. A regression assertion checks that the real review-candidate file (size, mtime_ns, SHA-256) and the whole `app/public/data` tree are unchanged.
- New test `test_catalog_build_is_deterministic_and_matches_the_committed_outputs`:
  - Two temporary builds are byte-identical.
  - `bytes` equals the on-disk size.
  - No CRLF in the output.
  - A fresh build has the committed `indexHash` and `integritySha256`.
- New session guard `pipeline/tests/conftest.py` with `pipeline/tests/protected_paths.py`. It hashes every file under these paths before and after the whole test session and fails the run if any file is added, removed or modified:
  - `benchmark/g1/{corpus,gold,audit,results}`
  - `reports/release/source-candidates`
  - `data/{source-documents,review-candidates,guide}`
  - `app/public/data`
- New `test_test_isolation.py` proves that the guard detects modified, added and removed files.
- `test_employer_site.py` copied all of `app/` into `tmp_path`, including `node_modules`. It now uses the same exclusions as `build_site`. This was a speed problem, not a production write.
- Audit of the other test write sites (`write_text`, `write_bytes`, `copytree`, `open("w")`): all target `tmp_path` or monkeypatched temporary paths.

### 2.2 Evidence

- Full suite: no guard error. The review-candidate file hash was `0992554f…` both before and after the full suite.

### 2.3 Hook change (addendum item 8)

- `engine-tests-on-save` keeps the same name and matcher. It now runs `kiro_hook.py tests-on-save`, which collects tests without running them. A saved test module is collected alone; any other matched save collects the suite. No test body runs and nothing is written.
- New `kiro_checks.tests_on_save` and dispatcher entry `tests-on-save`.
- The full suite remains in `after-task-checks` (`task-complete`).
- New tests check two things: no PostFileSave hook runs the full suite while after-task-checks still does, and the on-save check collects only the saved module.
- Hook log (`docs/kiro-evidence/hook-runs.log`) from 14:10 UTC to the end of this run: `tests-on-save` 15 runs, all pass; `spanish-literal-guard` 32 runs, all pass. There were no `tests-engine` save runs after the change.
- `docs/17` §4 still describes the original hook design. That is documentation drift, not changed here.

## 3. Task 3: service workflow

| Finding | How confirmed | Fix |
|---|---|---|
| `NameError: app` in `test_a_translator_cannot_approve_and_an_approver_cannot_submit`, `test_a_changed_number_blocks_approval_over_http` and `test_a_newer_submission_supersedes_and_a_rejection_needs_a_reason` (4 call sites) | `ruff --select F821`: 4 errors | Unpack `app` from `env` |
| `test_migrations_are_idempotent_and_recorded` expected migration `[1]`, but the migrations are `[1, 2, 3]` | Read the code | Assert against `MIGRATIONS` |
| Translation-request ID came from a second-resolution timestamp. Assigning the same statement twice in one second hit `UNIQUE constraint failed: translation_requests.request_id` and returned HTTP 500. The NameError had hidden this. | Full-suite run (traceback in `evtmp\v_py_full.txt`) | Random ID `req-<secrets.token_hex(8)>` |
| A later review could overwrite a recorded independent review, even after adjudication. That changed the status while `worker_display_eligible` stayed 1 (fail-open). | Read the code (UPDATE had no status guard); covered by a new test | Reviews are refused with 409 once both exist or the pair has left the review states |
| Re-adjudication was allowed, and adjudication was open after two rejections | Read the code | Adjudication only from `INDEPENDENT_REVIEW_COMPLETE` or `DISAGREEMENT`, and only once |
| Two independent rejections were recorded as `DISAGREEMENT` | Read the code | Now `REJECTED`. Any mixed decision or `DISCUSS` is still `DISAGREEMENT`. |
| The import route hard-coded the repository file, so workflow tests could only review real Paraquat pairs | Read the code | `Settings.accepted_candidates_path`, read-only, defaults to the same production file. Tests inject a SYNTHETIC packet. |

New or extended tests in `pipeline/tests/test_service_workflow.py`:

- **Application initialisation and restart:** full schema present, no re-applied migrations, audit chain valid.
- **In-place upgrade:** a v1 database upgrades to v3.
- **Source-document registration:** main and 2018 supplement stored separately; re-import is idempotent.
- **Tampered packet:** rejected (422).
- **Pre-approved packet:** rejected (422).
- **Synthetic review workflow:**
  - first review, then independent review;
  - the same person cannot be the second reviewer;
  - disagreement state;
  - two rejections are final;
  - the adjudicator must be distinct and qualified;
  - display eligibility is set only by adjudication;
  - re-review and re-adjudication are refused;
  - audit rows are written.
- **Unauthorised approval:**
  - translator;
  - auditor;
  - another person's qualification;
  - an approver trying to adjudicate;
  - no qualification.

  These cases run on real Paraquat data as well as synthetic data.

Real Paraquat associations are only imported and checked as still pending. **No test approves or adjudicates a real pair.** All reviewer identities in the tests are synthetic accounts in a temporary database.

## 4. Task 4: employer console

- `node --check pipeline/ev_service/console/console.js` exited **1** with `SyntaxError: missing ) after argument list` at line 130 in `sourcepacket()`. The documents loop never closed `out.append(`.
- Fix: one closing parenthesis and a semicolon. `el()` skips the `null` child.
- Re-check: exit **0**.
- The console has not been exercised in a browser: **PENDING**.

## 5. Task 5: production build

- **Workbox `ExtendableEvent` errors.** These are the errors recorded in `evtmp\tsc2.txt`. They had already been resolved before this run by type-checking the service worker separately: `tsconfig.sw.json` uses `lib: ["ES2022","WebWorker"]`, and `src/service-worker.ts` is excluded from the DOM `tsconfig.json`. No change was needed. Both configs keep `strict`, and no `any` was added.
- **`npm run build`** (runs `npm run typecheck` first): exit **0**. Both `tsc` passes printed no errors. Vite built 21 modules. The PWA `injectManifest` built `dist/service-worker.js`.
- **Service worker:** `node --check dist/service-worker.js` exit 0. The precache has 10 entries: shell assets, `data/index.json` and both package JSON files.
- **Finding, not changed:** the service-worker comment says package JSON is deliberately not cached and goes only through `PackageStore`. `globPatterns` includes `json`, so both packages are precached. The app still verifies hashes after a cache hit. This is offline behaviour (GATE-002 scope), so it needs a decision.
- **`dist` now holds the real catalog.** The index, both packages and both PDFs are byte-identical to `app/public/data`, and `synthetic: false`. The stale synthetic dist and the 68-byte placeholder are gone.
- **Vitest:**
  - First run: exit 1, 7 failed / 18 passed. Cause: the synthetic fixtures were older than the `HUMAN_PROVENANCE` rule in the validator, and the human-reviewed fixture record lacked `requestId`, qualifications and review.
  - Fix: `python scripts/make_app_fixtures.py` (exit 0) regenerated the SYNTHETIC fixtures from the current generator.
  - Second run: exit **0**, **25/25 passed**, 6 files.

  The vitest config and setup (`jsdom`, `fake-indexeddb`, Node `Blob`) were already stable and were not changed.
- **Routes:**
  - `route.test.ts` and the app journey test (search, confirmation, verified download, reader) pass on synthetic data.
  - The real-catalog routes `#/p/87290-35` and `#/r/87290-35/087290-00035-20220824` have not been exercised in a browser: **PENDING**. `app/e2e/worker_e2e.py` still expects synthetic text.

## 6. Commands run (exit codes read from captured output)

| Command | Exit | Result |
|---|---:|---|
| `python scripts/verify_accepted_sources.py` (first version) | 1 | Integrity checks pass. The failures were explained in §1.2, and the script was then refined. |
| `python -m ruff check --select F821,F811,F841,F401` on the service files and tests | 1 | 4× F821 `app`, 1× F401 (pre-existing) |
| `node --check pipeline/ev_service/console/console.js` | 1 | SyntaxError at line 130 |
| same, after the fix | 0 | OK |
| `python -m pytest pipeline/tests -q -rfE` (full suite, first run; **superseded**, see "M1 Python validation") | 1 | **752 passed, 2 failed, 1 skipped**, 70.8 s. Failures: the request-ID collision (real defect) and a stray assertion from my own edit. |
| `python -m pytest pipeline/tests -q -rfE --junitxml=…` (full suite, final M1 validation, 20:41 IST) | 0 | **754 passed, 0 failed, 1 skipped**, 71.8 s |
| `python -m pytest pipeline/tests/test_service_workflow.py pipeline/tests/test_service_security.py -q` (fix verification) | 0 | **66 passed** |
| `npm run build` (includes `npm run typecheck`) | 0 | Pass |
| `node --check app/dist/service-worker.js` | 0 | OK |
| `npm test` | 1 | 7 failed / 18 passed (stale synthetic fixtures) |
| `python scripts/make_app_fixtures.py` | 0 | Synthetic fixtures regenerated |
| `npm test` (fix verification) | 0 | **25 passed** |
| `python scripts/verify_accepted_sources.py` | 1 | All integrity checks pass. Two open defects: transfers stored as plain aliases (§1.5) and catalog `bytes` vs CRLF files (§1.7). |
| `python -m ruff check --select F` on all changed Python files | 1 | 2× F401 unused import, both pre-existing (`domain.py` `ExtractedItem`, `test_accepted_sources.py` `LANNATE_ID`) |

Notes:
- `execute_pwsh` returned before the full suite finished. I read the result after one bounded `Wait-Process` on that single pytest process. There was no polling loop and no retry.
- After the two fixes I re-ran only the service files, not the full suite. No other code changed after the full run.
- The full Ruff backlog (148 findings) was not addressed.

## 7. Files changed

- `.kiro/hooks/engine-tests-on-save.json`: the on-save hook now runs collection only.
- `scripts/kiro_checks.py` (`tests_on_save`) and `scripts/kiro_hook.py` (`tests-on-save` subcommand).
- `scripts/verify_accepted_sources.py`: **new**, read-only integrity report.
- `scripts/build_accepted_demo.py`: explicit `review_dir`.
- `pipeline/ev_pipeline/release/accepted_catalog.py`: required `review_dir`, LF writes, unused code removed.
- `pipeline/ev_service/domain.py`:
  - immutable reviews;
  - adjudication state guard;
  - unanimous rejection becomes `REJECTED`;
  - random request ID.
- `pipeline/ev_service/config.py`: `accepted_candidates_path`.
- `pipeline/ev_service/app.py`: the import route uses the setting.
- `pipeline/ev_service/console/console.js`: missing `)`.
- `pipeline/tests/conftest.py` and `pipeline/tests/protected_paths.py`: **new**, session guard.
- `pipeline/tests/test_test_isolation.py`: **new**.
- `pipeline/tests/test_accepted_sources.py`: tmp-only builds, regression assertion, determinism test.
- `pipeline/tests/test_service_workflow.py`: NameError fixes, migration assertion, new service tests.
- `pipeline/tests/test_kiro_hook.py`: hook regression tests.
- `pipeline/tests/test_employer_site.py`: copy exclusions.
- `app/tests/fixtures/*`: regenerated SYNTHETIC fixtures (generator unchanged).
- `app/dist/*`: rebuilt by `npm run build`.
- `reports/release/NEXT-RELEASE-BLOCKERS.md`: this file.

Not changed: `app/public/data/*`, `data/review-candidates/*`, `data/source-documents/*`, `reports/release/source-candidates/*`, `benchmark/g1/*`, steering, ADRs and `AGENTS.md`.

## 8. Remaining blockers

*N5 reconciliation (2026-11-28):* later milestones settled several items below. The original wording is kept for history. The current submission status is in `docs/submission/FINAL-SUBMISSION-CHECKLIST.md`.

- **Item 3:** settled in the N2 closeout. Each document has a `pageContentDigest`, and the container hash is named `containerSha256` (N4).
- **Item 6:** done in N3/N4. The transfer is published in the catalog and shown with its date, previous company and a required acknowledgement.
- **Item 7:** statement boxes are the English table cells (N2/N4). Printed page numbers are `NOT_DETECTED`; the physical page is recorded.
- **Item 8:** done in N4. Catalog rebuilt with LF line endings, and the `bytes` fields match the files on disk.
- **Item 9:** the real catalog was run in a browser by `app/e2e/n4_e2e.py` (N4, desktop Chromium). `worker_e2e.py` itself is still out of date.
- **Item 17:** the worker app was run in desktop Chromium (N4). The console and real devices are still not tested.
- **Still open:** items 10, 11, 12 and 13–16.

**Decisions needed (human or PO)**

*N1 update (2026-11-27):* items 1, 2, 4 and 5 were settled by the PO's N1 instruction and are recorded in `docs/20` as DEC-024 to DEC-026. The original wording is kept below for history.

1. ~~Addendum item 2 conflicts with I8 and Rule C (single exact notice).~~ **Decided (DEC-024):** the exact notice is kept, and the reason is shown as a separate chip. The Spanish chip wording is PENDING native-speaker review (NFR-013).
2. ~~Addendum item 1: a DEC entry amending ADR-002, then a coordinated status rename.~~ **Deferred (DEC-025):** status names are unchanged.
3. Addendum item 6: per-document "separate hashes" for page ranges of one PDF. Define a page-range digest or accept the shared file hash. **Still open.**
4. ~~`AGENTS.md` invariants 1 and 9 contradict the current steering.~~ **Resolved in N1:** `AGENTS.md` is aligned with ADR-001 and ADR-002.
5. ~~Service-worker precaching of package JSON versus the documented `PackageStore`-only design.~~ **Decided and implemented (DEC-026):** the service worker precaches the app shell only, and the build fails if the manifest is not shell-only.

**Engineering (needs a rebuild or a contract change)**
6. **Rule D:** 352-384 → 61842-55 must be shown as an explicit transfer, not an alias. Needs a catalog field, identity-screen copy and a rebuild.
7. Package contract: mark page-level bboxes and add printed page numbers (addendum item 4).
8. Catalog rebuild, when authorised, to replace the CRLF files and correct `labels[].bytes`. Content hashes will not change; the test asserts this.
9. `app/e2e/worker_e2e.py` still expects synthetic text and needs updating for the real catalog. Real-catalog routes have not been run in a browser.
10. `ev_pipeline/site.py` (the legacy employer site builder) still copies the raw `app/` directory instead of the Vite `dist`.
11. Source-candidate reviews record the stored text hashes, not hashes the reviewer's client confirms it saw. The Guide verification flow does require that confirmation.
12. Final reports `reports/implementation/{FINAL-IMPLEMENTATION-REPORT.md, FINAL-IMPLEMENTATION-STATUS.json, E2E-TEST-RESULTS.md, KNOWN-LIMITATIONS.md}` are not written.

**Human work, PENDING**
13. All 35 Paraquat associations need a qualified first review, an independent review and adjudication.
14. G1: 0 of 264 Guide entries verified, 0 of 20 labels annotated. The decision stays `INCOMPLETE` and the 60% threshold is unchanged.
15. Lannate: OCR or page-image review of pages 3–33.
16. GATE-002 offline device testing, GATE-003 audio, and native Spanish review of UI copy.
17. Console and worker app in a real browser and on a device.
