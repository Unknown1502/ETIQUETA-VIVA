# Devpost submission draft: Etiqueta Viva

Draft text for the Devpost form. Every claim maps to a file in this repository. Before pasting, re-check [FINAL-SUBMISSION-CHECKLIST.md](FINAL-SUBMISSION-CHECKLIST.md). The public repository, the working app URL, the demo video on a real phone and the license are not ready yet.

## Project title

Etiqueta Viva

## Tagline

Read the safety sections of an EPA pesticide label with the source on screen, and no Spanish that a person hasn't approved.

## Category

Frankenstein. Etiqueta Viva stitches together:

- EPA's PPLS product records and label PDFs;
- EPA's Spanish Translation Guide for Pesticide Labeling (ingested, and held behind a human-verification gate);
- the Worker Protection Standard context (the app never stands in for required postings, the warning sign or re-entry rules);
- browser storage that keeps a verified label on the device.

## Inspiration: the problem

Pesticide handlers mix, load and apply concentrated products, and the label is the legal authority on protective equipment and first aid. It is written in English. In the Department of Labor's National Agricultural Workers Survey (2021–22), 34% of crop workers said they read English "not at all" and 19% "a little". Spanish safety sections are being phased onto pesticide labels under PRIA 5 on a schedule that runs to December 2030. Until then, a worker holding a jug often has the English label and nothing else.

The obvious fix, machine translation, is the dangerous one. One dropped "not", one changed number or one wrong body part in a first-aid instruction is a safety failure.

## What it does

Etiqueta Viva is a mobile-first web app that helps a handler find the right label and read its safety statements, with proof of where every statement comes from.

- **Find the right product, never a guess.** Search by product name, a registered brand name or EPA registration number. For example, "FBN Paraquat 3 SL" resolves to WILLOWOOD PARAQUAT CONCENTRATE, EPA 87290-35, through EPA's own brand-name record. The worker must confirm the name and the registration number. Nothing is preselected.
- **Registration transfers, stated plainly.** Containers can carry an older number. `352-384 → 61842-55` is shown as a registration transfer, dated 12 January 2023 as given by EPA, from the previous company CORTEVA AGRISCIENCE, LLC. The worker must acknowledge it before going on.
- **English first, with evidence.** Each safety statement is shown in the English printed in EPA's label file. For Paraquat, the 35 statements come from the English column of a 2018 bilingual supplement inside that file, and every statement's evidence names that document and its date. "See it on the label" opens the exact table cell cropped from the PDF page, with its source document, page number and hashes. Where the PDF text layer has a glyph it can't map, the text keeps the raw marker and the crop shows what is actually printed.
- **An honest notice instead of a guess.** When no approved Spanish exists, the worker sees the exact notice "Sin traducción oficial disponible en esta guía.", which says that no official translation is available in this guide. The reason appears on a separate chip, such as "Pending human review".
- **The right document, disclosed.** EPA's Paraquat file contains the 2022 main label and a 2018 bilingual supplement whose Spanish is still under review. Workers get a reproducible derived extract of pages 1–40 with its own hash, labelled "derived extract … Not an independently published EPA file". They never get the composite file. We don't claim that the supplement's wording matches the 2022 main label.
- **Explicit, verified download.** One label version is downloaded only after confirmation. The package, the document and every evidence image are checked against recorded SHA-256 hashes before anything is stored, and checked again every time they are read. The app is designed to work without a signal; this has been tested only by simulating offline in desktop Chromium, not on phones.

**Today the app publishes no Spanish safety translation.** The 35 English–Spanish pairings found in the Paraquat supplement are waiting for independent human review, so workers see English and the notice. That is the system working as designed.

## How we built it

- **Build pipeline (Python 3.11):**
  - It fetches EPA PPLS records and builds label URLs only from validated PPLS fields.
  - It extracts PDF text and table cells with pdfplumber, computes statement boxes and crops, and builds one package per label file.
  - It runs fail-closed validators. A package is rejected for Spanish on a non-approved status, a reviewer-only image, a container PDF offered as the worker document, a bare unnamed hash, or a missing provenance field.
- **Worker app:**
  - A static Preact + strict TypeScript PWA built with Vite, with IndexedDB storage through `idb`.
  - Its service worker precaches only the app shell, and its own validator mirrors the Python one.
  - There is no runtime server, no analytics and no LLM. The phone never calls EPA.
- **Review service:**
  - An internal FastAPI + SQLite tool where people review candidate Spanish.
  - Roles enforce separation of duties: an independent second review and adjudication when reviewers disagree.
  - Passwords use Argon2id, unsafe requests need a CSRF token, and every change goes into a hash-chained, append-only audit log. There are no default accounts.
- **Deterministic Guide matching:** an exact, normalized matcher for the EPA Spanish Translation Guide, with no network, clock or randomness. Hypothesis property tests check that:
  - adding or removing a negation never matches;
  - changing a digit never matches;
  - a substring is never accepted;
  - results don't depend on load order.

  Fuzzy matching is banned by a scan. The matcher is held back from workers until the G1 gate passes.
- **Verification:**
  - 1,092 Python tests passed, 1 skipped (no Guide entry has been verified by a person) and 1 deselected (`test_packet_generation_is_reproducible`, which re-runs the G1 packet generator and would rewrite protected files) in a protected-safe run on 2026-12-02; 165 TypeScript (Vitest) tests passed in 23 files, a separate suite from the Python one (run after the F-17 manifest change, 2026-12-02); a later scoped pytest run of two files only, the employer-site and documentation-consistency tests, passed 48 (not a full Python run). `mypy --strict` and the selected `ruff` rules are clean. The earlier full run without the deselection reported 1,088 passed and 1 skipped; its raw output was not kept, see `FINAL-SUBMISSION-CHECKLIST.md`.
  - The production build passes, including a check that the built output has the security-header file and none of the legacy worker files.
  - A Playwright browser test against the production preview passed 6 scenarios with 48 checks and blocked all requests to `*.epa.gov`.
  - A second browser script ran 24 checks at a 360×800 phone-sized viewport in desktop Chromium: the confirm button is within two screens, touch targets are 44 px, the language is remembered, and the one verified bullet glyph reads as a bullet. It is not a phone test.
  - A separate check pressed the app's "open main label extract" button in desktop Chrome, and Chrome's PDF viewer rendered the extract. Phone browsers have not been tested.

## What makes it distinctive

- **It is designed to say "we don't know".** Missing Spanish is a visible, explained state, not an error and not a guess.
- **Three Spanish pathways, never merged:**
  - Spanish printed in EPA-accepted labeling, with a person confirming the pairing;
  - a person-verified EPA Guide entry, only after a 20-label accuracy gate;
  - an independently reviewed human translation.

  Each keeps its own status and provenance. There is no single "verified" flag and no blended coverage number.
- **Provenance down to the pixel and the byte.** Every statement points to a document, a page, a cell box and a crop hash. The worker document has its own hash and names the file it was cut from.
- **The safety rules are enforced in code, not just written down.** Validators in two languages reject unsafe packages, a scan blocks hand-written Spanish strings in source code, and tests fail if any protected evidence file changes.
- **Truthful about its own limits.** Our coverage gate (G1) is defined before results: at least 60% of eligible statements, zero negation errors, zero false accepted translations and a full human audit. It is reported as INCOMPLETE, because the human verification it requires has not been done.

## How we used Kiro

First, what Kiro did not do:

- The engineering documentation and the first-draft spec were drafted outside Kiro, by another AI coding assistant, on 2026-11-26, and imported into Kiro (`docs/17` §0).
- Claude Code produced the repository audit and the source-candidate packet.

Kiro IDE then ran the implementation as milestone-driven engineering:

- **A spec:** requirements, design and tasks in `.kiro/specs/etiqueta-viva/`, revised in Kiro.
- **Steering files** carrying the twelve safety invariants and the rules for human-only actions.
- **Agent hooks:** 524 Kiro-triggered runs were recorded in `docs/kiro-evidence/hook-runs.log` by 2026-11-28 11:17 UTC, including 423 Spanish-literal-guard checks. Task-level hooks were never observed.
- **Decision records:** DEC-001 to DEC-027 and three ADRs.
- **Five milestones:** M1 and N1 to N4, each closed with full test runs and a written report.

Details and evidence: [KIRO-WRITEUP.md](KIRO-WRITEUP.md).

## Challenges we ran into

- **One EPA file, two documents.** The Paraquat label file holds a 2022 label and a 2018 bilingual supplement. We had to give workers the main label without the pending Spanish. The answer was a reproducible derived extract, verified page by page.
- **Text layers lie.** 15 of 35 English statements contain an unmapped-glyph marker. We kept the text verbatim and put the printed crop one tap away, so the page, not the extracted text, is the reference.
- **A bug the browser caught.** The final browser test found that the TypeScript parser dropped registration relationships, so every real download failed its integrity check. It failed closed, as designed, and a regression test now covers the fix.

## Accomplishments we're proud of

- A complete worker flow on real EPA data: identity, transfer handling, English reading, evidence crops and verified storage.
- No unapproved Spanish safety text anywhere a worker can reach, enforced by validators and tests.
- A reproducible, hash-verified catalog: tests check that the committed data equals a fresh build.

## Known limitations

- **No Spanish safety translation is published yet.** Pairings await qualified, independent human review. 0 of 264 Guide entries are verified, and the G1 gate is INCOMPLETE.
- **Two products only:** Paraquat (87290-35) and Lannate LV (61842-55). Lannate pages 3–33 have no usable text layer and need OCR or page-image review.
- **The Paraquat statements come from the bilingual supplement's English column** (document `087290-00035-20220824-supplement-2018-08-31`, pages 42–49, dated 2018-08-31), as the evidence states. The main label pages 1–40 are offered only as the derived extract and have not been split into statements. Each reader row names its source document, date and page; the evidence view adds the hashes and the crop.
- **15 of the 35 English statements contain a `(cid:120)` text-layer marker** where the printed label has a bullet. The stored text and its hash are kept verbatim. The reading view shows that one verified glyph as a bullet (display only; the owner approved this narrow mapping, and the glyph evidence is in `reports/qa/D01-glyph-evidence.md`), and each such statement's source details show the unmodified extracted text. Any other raw glyph id would stay visible and be flagged. Section-heading rows are still counted among the 35: classifying them is deferred.
- **No camera scanning and no audio** in this build.
- **Opening the label PDF has been checked in desktop Chrome only.**
- **Offline has not been tested on any phone.** Only desktop Chromium offline emulation has been run.
- **Not deployed.** It runs locally from the production build. The owner chose Cloudflare Pages for the static frontend only; nothing is deployed, and backend hosting and the API origin are undecided. The header file (CSP, `nosniff`, `no-referrer`, `frame-ancestors`) and its build-time check are ready, but the live headers have not been verified because there is no deployment.
- **The Spanish interface text** (buttons and banners, not safety content) awaits native-speaker review.
- **Review-service accounts.** An administrator no longer acts as a reviewer, and no one can qualify themselves, but software cannot tell whether two accounts belong to two different people, and the reviewer-qualification policy is not written yet. Until a second qualified human exists, no review decision can be called independent. The authorization code had an independent four-model audit (`reports/qa/AUTHORIZATION-AUDIT-2026-12-01.md`) and then a re-audit by its author (`reports/qa/FINAL-AUTHORIZATION-AUDIT-2026-12-01.md`) that returned FAIL: a blind-review leak and a qualification regression, both fixed on 2026-12-02, and a worker-data privacy boundary (an allowlist that keeps reviewer identities, notes and rejected alternatives out of anything a worker receives) was added at the owner's decision. The corrected code has not had a second independent audit, and this is not a certification.
- **No user research or validation yet.** The personas are built from published evidence.
- **No re-entry interval features,** by design.

## What's next

- Qualified, independent human review of the 35 Paraquat pairings in the review service, then publication of only the approved ones, each still shown with its English source.
- G1: human gold annotation of the 20 frozen labels, human verification of Guide entries, and a full audit. If G1 is not met, the Guide pathway stays off.
- Testing on real phones (airplane mode, storage eviction, gloves and glare), then a hosted static deployment.
- OCR or page-image review for labels without a text layer, such as Lannate.
- Conversations with farmworker health and safety organisations before claiming anyone uses or wants it.

## Built with

Python · pdfplumber · pypdf · Pillow · FastAPI · SQLite · Hypothesis · TypeScript · Preact · Vite · Workbox · IndexedDB (idb) · Vitest · Playwright · Kiro
