# Final submission checklist

Status as of 2026-11-28 (N5, reconciled against `docs/19`).

Statuses:

- **PASS**: done, with evidence.
- **PENDING**: in progress, or waiting on a person or an approval.
- **BLOCKED**: cannot proceed by design or without a prerequisite.
- **NOT STARTED**.
- G1 shows its recorded decision, **INCOMPLETE**.

**This project is not ready to submit.** Several required items below are NOT STARTED or PENDING.

## Deadlines (from `docs/19` §1; re-check kiroween.devpost.com/rules on submission day)

| Deadline | When | Status |
|---|---|---|
| Kiro credits: request with ID check | **Tue 2026-12-01, 12:00 PM PT** | PENDING: owner action. The agent cannot see whether it has been done |
| Final submission (no edits afterwards) | **Fri 2026-12-04, 2:00 PM PT** | NOT STARTED |

## Build and tests

<!-- pytest-protected-safe passed=1092 skipped=1 deselected=1 -->
**Which Python run each number comes from.** (1) *Protected-safe run*, the one quoted in `DEVPOST.md`: `python -m pytest -q -p no:cacheprovider --deselect tests/test_g1d_packets.py::test_packet_generation_is_reproducible` in `pipeline/`, **1,092 passed, 1 skipped, 1 deselected**, exit 0; the deselected test re-runs `reports/g1/d/generate_packets.py`, so this run cannot rewrite protected G1 files, and it does **not** claim that test passed. (2) *Earlier full runs* (`python -m pytest -q`, nothing deselected, protected files eligible to be rewritten byte-identically): 1,075 passed + 1 skipped (N11, 131 s), then **1,088 passed + 1 skipped** (N12, 131 s, `reports/qa/N12-EXTRACTION-CACHE-FINDING.md`). Their raw pytest output was not preserved, only the summaries in those reports; both are consistent with the 1,089 tests collected at that time (1,088 + 1 skipped, exit 0 means no failure). The numbers differ because tests were added (N12: +13; F-01/F-03/F-07/F-13 remediation: +5 Python, +17 TypeScript; F-17: +10 TypeScript). (3) *Scoped pytest*, 2026-12-02 after F-17, `S05-pytest-employer-and-counts.log`: `python -m pytest -q -p no:cacheprovider tests/test_employer_site.py tests/test_submission_counts.py` in `pipeline/`, **48 passed**, exit 0: two files only, **not** the full Python suite. A consistency test (`pipeline/tests/test_submission_counts.py`) checks that passed + skipped + deselected equals the number of tests pytest collects.


| Item | Status | Evidence / note |
|---|---|---|
| Python suite | PASS | Protected-safe run 2026-12-02 (see above): 1,092 passed, 1 skipped (no human-verified Guide entries), 1 deselected, exit 0 (earlier full runs: 1,075/1 after the worker-privacy (DEC-036) implementation, 1,088/1 after N12; baselines before that: 886/1 before the QA-register fixes, then 907/1, 944/1, 1,008/1; 189 tests added in all) |
| TypeScript tests | PASS | `npm test` (Vitest only, in `app/`): 165 passed, 23 files, exit 0 (2026-12-02 15:49, after the F-17 manifest tests, `S03-vitest-full.log`; baselines: 62 passed in 13 files, then 87 in 16, then 125 in 18, then 138 in 19, then 155 in 22). This is the TypeScript suite, not a count of all application tests. `npm run typecheck` exit 0. Run from a `C:/` upper-case drive path: from a lower-case `c:/` working directory Vitest fails to start (duplicate module paths) |
| Production build | PASS | `npm run build`: exit 0, 7 shell-only precache entries, no precache problems (2026-12-01). `public/_headers` ships in `dist`, and `scripts/verify-dist.mjs` (part of the build) found no header problem and no legacy worker file in `dist` |
| Browser E2E, scenarios A–F | PASS | `app/e2e/n4_e2e.py`, desktop Chromium against `npm run preview`: 48 checks, 0 `*.epa.gov` requests (`reports/implementation/n4-browser-e2e.json`), re-run 2026-12-01 on a fresh build (one expectation updated for the D-01 bullet display). Both e2e scripts refuse a `dist` older than the sources |
| Browser checks of the QA-register UI fixes, 360×800 | PASS | `app/e2e/ui_fixes_e2e.py`, desktop Chromium with a phone-sized viewport (not a phone): 24 checks, 20 before plus 4 for the D-01 bullet display (`reports/implementation/ui-fixes-e2e.json`). Confirm button at 1,534 px of a 1,859 px page, was about 4,100 px (2026-12-01; after the F-03 warning block was added the audit script measured 1,556 px of a 1,882 px page at 360×800, still within two screens) |
| Static analysis | PASS | `mypy --strict` on `match`, `guide`, `translate`, `ev_service`: no issues in 30 source files (2026-12-02). `ruff` rules F, B, E4, E7, E9: clean. Line-length (E501) and ambiguous-name (E741) findings are left |
| Legacy plain-JS tests (`node --test app/tests/*.test.mjs`) | PASS | 69 of 69. Two fixture-drift test bugs fixed; no legacy code changed. These files are still read by the employer-site builder, see `app/LEGACY-JS.md` |
| Build-time dependency advisories | PARTIAL | Production: 0. Build chain: the critical `cross-spawn` advisory is fixed (lockfile 7.0.6 to 7.1.2); 4 moderate remain (`glob`, `minimatch`, `workbox-build`, `vite-plugin-pwa`). No fixed release exists: the latest `workbox-build` still depends on `glob@^11`. Build-time only, not shipped |
| PDF viewer: the extract opens and renders, desktop Chrome | PASS | `app/e2e/pdf_viewer_check.py` (N5, headless Chrome 158). The app's own button opened a `blob:` tab with content type `application/pdf`, and nothing was downloaded. The agent looked at the screenshot (`screens/n5-pdf-viewer-derived-extract.png`) and saw extract pages 1–2 rendered. Pages beyond that first view were not inspected in the viewer |
| PDF viewer on phone browsers | PENDING | Untested. Chrome on Android may download the file instead of showing it |
| Source-data verifier | PASS | `scripts/verify_accepted_sources.py`: 35/35 checks (N4) |
| Safety scans (Spanish-literal guard, forbidden constructs, `.kiro` structure, Guide provenance, G1 integrity) | PASS | Re-run in the N5 reconciliation by calling `scripts/kiro_checks.py` directly, so nothing was written to the hook log |
| Python dependencies fully declared in `pipeline/pyproject.toml` | PENDING | Several required packages are missing from the file; the README lists them for a manual install |
| Legacy `app/e2e/worker_e2e.py` | DONE | Deleted (stale; superseded by `n4_e2e.py`) |
| Numbers in `DEVPOST.md` equal the latest recorded run | PASS on 2026-12-02 | Python 1,092 passed / 1 skipped / 1 deselected (protected-safe), TypeScript (Vitest) 165 in 23 files, scoped pytest (employer-site and documentation-consistency files only) 48 passed; the 48 + 24 browser checks are the 2026-12-01 results of the existing scripts (not re-run in the 2026-12-02 remediation). **Re-run everything on submission day and update these lines again** |

## Demo

| Item | Status | Evidence / note |
|---|---|---|
| Demo script | PASS | `docs/submission/DEMO-SCRIPT.md`. Every flow passed in desktop Chromium |
| Demo statement checked against its source | PASS | `p49-T1-R05`, the 24-hour emergency line from the 2018 supplement, page 49. Its text matches the PDF text layer inside the cell box word for word (line-break whitespace aside), the crop hash matches, and the agent compared the crop image with the text. This is not a human check: the presenter re-checks it before filming. Statements with the `(cid:120)` marker are not used |
| Timing (target 2:30) | PENDING | 354 words: about 2:22 at 150 words per minute, about 2:32 at 140. Not spoken aloud or timed |
| **Video on a real phone** (required by `docs/19`) | PENDING | Not filmed. A desktop recording with a mobile-sized viewport does not count and is never described as a phone |
| Phone filming procedure | PENDING | Written in `DEMO-SCRIPT.md`, not yet tried. Android: USB port forwarding to `localhost`. iOS: needs an HTTPS origin, which requires an owner decision (deployment, tunnel or local certificate) |
| Airplane-mode segment on a phone | BLOCKED | Needs GATE-002 to pass on that device first. Until then the video leaves it out, or uses the desktop clip captioned "Browser offline simulation (Chrome DevTools). Not a device test." |
| Desktop rehearsal take | NOT STARTED | |
| Video uploaded (public, under 3 minutes, no copyrighted music) | NOT STARTED | |
| Screenshots | PASS | 10 PNGs in `docs/submission/screens/`, with captions in `screens/README.md`. All are from headless desktop Chrome; none is from a phone. `n4-d-offline-reader-crop.png` shows a `(cid:120)` row and does not show the offline status bar, so it is not recommended for the gallery without a caption |

## Repository, license and deployment

| Item | Status | Evidence / note |
|---|---|---|
| **Public GitHub repository** | NOT STARTED | Waiting for the instruction `GIT APPROVED`. No Git repository exists in the workspace |
| Commits and push | NOT STARTED | Needs `GIT APPROVED` |
| **OSI license** | PENDING approval | Waiting for `LICENSE APPROVED: Apache-2.0`. DEC-012 proposes Apache-2.0 (status PROPOSED). No LICENSE file exists |
| **Deployment and unrestricted app URL** | NOT STARTED | Not authorized. Frontend host chosen by the owner: Cloudflare Pages (preparation only; no project, no account setup, no secrets, no automatic deployment). Backend hosting and the API origin are undecided. `docs/19`: free, unrestricted until judging ends (2027-01-29), no login needed |
| `.gitignore` | PASS | Secrets, `.env*`, databases, build output, caches and local temp files are excluded. Every evidence and data folder is kept |
| `.kiro/` not ignored | PASS | Checked with git's ignore rules (pathspec): 21/21 `.kiro/` files kept |
| Secret scan | PASS | Re-run in the N5 reconciliation over every non-ignored text file: no credentials found |
| Stray file `err.txt` at the root | PENDING | A command-output file from 2026-11-26. `.gitignore` excludes it; deleting it is the owner's call |
| Third-party data and reuse terms | PENDING | Owner confirmation needed. `docs/19` treats EPA data as US federal works, but label text is written by the registrants. PNASH content (`DEC-012`): a search found only references to PNASH in planning, steering and research documents, and no PNASH file |
| Category: Frankenstein | PENDING | `docs/19` lists it as "proposed"; owner to confirm |
| Pre-existing-work disclosure | PENDING | `docs/19` asks the team to disclose that the research reports and documentation were created 2026-11-24…26, with no code from before Oct 30. The owner confirms those dates and the research authorship |

## Devpost

| Item | Status | Evidence / note |
|---|---|---|
| Description draft | PASS | `docs/submission/DEVPOST.md` |
| Kiro write-up, including the `docs/17` §0 disclosure | PASS | `docs/submission/KIRO-WRITEUP.md`: spec package drafted outside Kiro (2026-11-26); Claude Code for the repository audit and source-candidate packet; Kiro for the implementation milestones |
| Devpost form filled in | NOT STARTED | |
| Submission | NOT STARTED | Not authorized |
| Bonus items (Kiro Crew App, social post, blog post; optional) | NOT STARTED | |

## Kiro evidence

| Item | Status | Evidence / note |
|---|---|---|
| `.kiro/` present (spec, 6 steering files, 9 hooks, 5 agents) | PASS | 21 files |
| Hook runs delivered by Kiro (`PostFileSave`, `Stop`) | PASS | 524 runs in `docs/kiro-evidence/hook-runs.log` by 2026-11-28 11:17:36 UTC; payloads in `docs/kiro-evidence/payloads/`. The log keeps growing with each agent turn's `Stop` hook |
| Dated follow-up to the 2026-11-26 hook record | PASS | `docs/kiro-evidence/hook-evidence-follow-up-2026-11-28.md`. `configuration-verification.md` is kept unchanged |
| Task hooks (`PreTaskExec`, `PostTaskExec`) | NOT STARTED | Never observed; no spec task was run from the Specs pane |
| Analyze Requirements (Specs pane) | NOT STARTED | Human IDE action, listed in `configuration-verification.md` |
| Custom agents exercised | NOT STARTED | Defined but not used |
| Agent Hooks panel screenshot | PENDING | Human IDE action (`configuration-verification.md`, step 2) |

## Human review and gates

| Item | Status | Evidence / note |
|---|---|---|
| **G1 coverage gate** | **INCOMPLETE** | `benchmark/g1/results/g1-results.json`. Needs human gold annotation (0/20 labels), human Guide verification (0/264 entries) and a 100% audit. Never marked PASS without those |
| **Human review of the 35 candidate pairs** (pathway A) | PENDING | All `HUMAN_REVIEW_REQUIRED`, reviewer fields empty. Needs a qualified first review, an independent review, and adjudication where reviewers disagree |
| **Native-speaker review of the nine Spanish UI strings added in N4** | PENDING | `source.derived`, `source.derivedFile`, `source.parentFile`, `source.derivedAfterSave`, `source.compositeWithheld`, `source.digest`, `reader.derived`, `evidence.cropFile`, `rel.transfer.dateSource` |
| Native-speaker review of the rest of the Spanish UI text (NFR-013) | PENDING | Includes the reason-chip wording (DEC-024) and the "Cargando…" placeholder in `app/index.html` |
| **Native-speaker review of the Spanish UI strings added in the QA-fix pass (2026-12-01)** | PENDING | `pending.title`, `pending.body`, `pending.retry`, `pending.cancel`, `save.failed`, `saved.phase.PACKAGE`, `saved.phase.DOCUMENT`, `saved.phase.EVIDENCE`, `saved.file`, `status.VERIFIED_GUIDE_TEMPLATE`, `status.UNAVAILABLE`, `status.AMBIGUOUS`, `status.REJECTED`, `status.STALE_VERSION`; and the reworded `product.pending` (now `{count}`-driven). `save.retry` was removed: it promised an automatic retry that no longer exists. These are interface text, not safety content |
| **Real-device offline testing** (GATE-002) | PENDING | Only desktop Chromium offline emulation has passed |
| Human translations (pathway C) | NOT STARTED | None submitted or approved |
| Audio (GATE-003) | NOT STARTED | No audio in the worker app |
| REI and re-entry (GATE-004) | BLOCKED | By design |
| User validation (G2) | NOT STARTED | No organisation contacted |

## Outstanding safety and evidence limitations (must stay disclosed)

| Limitation | Status | Note |
|---|---|---|
| No Spanish safety translation is published to workers | PENDING | Correct current behaviour. It changes only through human approval |
| 15 of 35 Paraquat English statements contain the `(cid:120)` marker | RESOLVED for display (DEC-028) | Owner-approved, display only: the reading view shows the one verified glyph as a bullet; stored text, `enSha256` and package bytes are unchanged; the source details show the raw text; other glyph ids stay visible and are flagged. Evidence: `reports/qa/D01-glyph-evidence.md`. The demo still avoids these statements |
| The Paraquat statements come from the 2018 bilingual supplement's English column, not from the 2022 main-label pages | PENDING | Disclosed in the evidence, README, Devpost draft and demo. Main-label statements have not been extracted. No claim is made that the two documents' wording matches |
| The reader's statement rows do not name their source document | RESOLVED | Every row shows the source document kind, date, ID and page (QA audit 2026-12-01: 35 of 35 rows) |
| Lannate pages 3–33 need OCR or page-image review | NOT STARTED | Marked `OCR_REQUIRED`. Unreadable text is not proof that no Spanish exists |
| Candidate original of the 2018 supplement (`087290-00035-20181114.pdf`) | NOT STARTED | Not retrieved or hashed |
| Camera/OCR product scanning | NOT STARTED | Typed search only in this build |
| Cosmetic: a leftover "Cargando…" placeholder stays at the bottom of each page; long hashes run past their cards on narrow screens | RESOLVED | Verified by the QA audit at six viewports (2026-12-01). Older screenshots in `screens/` may still show them: retake before use |
| Section-heading rows ("FIRST AID", "USE REQUIREMENTS") are shown as statements and counted in the 35 | DEFERRED (DEC-030) | QA D-13, deferred by the owner 2026-12-01. No automatic classification: a heuristic would risk hiding a real all-caps safety statement, and the 35 review candidates are frozen. Not completed |
| Security headers on the chosen host | PENDING | QA D-06. The owner chose Cloudflare Pages for the frontend (DEC-011). `app/public/_headers` ships in `dist` and `verify-dist.mjs` checks it at build time; nothing is deployed, so the live headers are unverified. After deploying run `node app/scripts/verify-headers.mjs <URL>`. Backend hosting and the API origin remain undecided |
| Admin account can act as every role, including reviewer and adjudicator | FIXED; policy OPEN (DEC-029, DEC-032 to DEC-035; DEC-036 decided and implemented) | The admin pass is removed, `admin` cannot be combined with review roles, self-issued qualifications are refused. A four-model audit (`AUTHORIZATION-AUDIT-2026-12-01.md`) and then an author re-audit (`FINAL-AUTHORIZATION-AUDIT-2026-12-01.md`, verdict FAIL) found a blind-review leak through the statements route and export (N1) and a qualification-reissue 500 (N3); both were fixed on 2026-12-02 and are covered by 64 new tests. Open owner decisions: the reviewer-qualification policy, how reviewer credentials are created (N4), whether source-candidate reviewers are blind to each other (N2), reissue rules, the release-stage choices V1-V6, and the proposed read-role table (`reports/qa/OWNER-DECISION-BRIEFS-2026-12-02.md`). **A second independent audit of the corrected code has not been run and is required before any deployment** |
| `docs/17` §4 still describes the original on-save test hook | PENDING | Documentation drift noted in M1 |
