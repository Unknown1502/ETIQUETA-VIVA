# Etiqueta Viva

> A mobile-first web app for reading the safety sections of official EPA pesticide labels. The English source is always on screen, every statement links to where it is printed in EPA's label file, and Spanish appears only from governed, human-approved sources. Designed to work without a signal (testing in progress; not device-verified).
>
> Kiroween 2026 · Category: **Frankenstein** · Status: **working prototype, not deployed.** G1 coverage gate **INCOMPLETE**. **No Spanish safety translation is published to workers today.**

## Status at a glance

| Area | Status (2026-11-28) |
|---|---|
| Worker app (search, identity confirmation, English reader, evidence crops, transfers, explicit download, IndexedDB storage) | Working in desktop Chromium against the production build (`npm run preview`) |
| Spanish safety content for workers | **None published.** 35 Paraquat English–Spanish associations are `HUMAN_REVIEW_REQUIRED`; 0 of 264 Guide entries are human-verified; no human translation is approved |
| G1 coverage gate | **INCOMPLETE** (`benchmark/g1/results/g1-results.json`). Not PASS |
| Offline | Desktop Chromium offline emulation passes; **no real-device test** (GATE-002 not PASS) |
| Opening the label PDF | The derived extract opens and renders in desktop Chrome (N5 check). **Phone browsers untested** |
| Deployment | **None.** Runs locally only |
| Demo video | **Not recorded.** A video on a real phone is required by the rules and is **PENDING** (see [DEMO-SCRIPT](docs/submission/DEMO-SCRIPT.md)) |
| Spanish interface text (buttons, banners, chips) | Drafted during development; **pending native-speaker review** (NFR-013) |
| User validation | **None.** No user organisation has been contacted (G2 open) |

## The problem

Pesticide handlers mix, load and apply concentrated products. The label is the legal authority on protective equipment, first aid and safe handling, and it is written in English. According to the project's evidence ledger ([docs/01](docs/01-evidence-and-traceability.md), sources accessed 2026-11-25):

- In the DOL National Agricultural Workers Survey 2021–22, 34% of crop workers said they read English "not at all" and 19% "a little" (E15).
- Spanish safety sections on pesticide labels are being phased in under PRIA 5 on a schedule that runs to December 2030 (E13).
- EPA's route to Spanish label text is the PPLS search; EPA's own Spanish instructions for it were marked "próximamente" (coming soon) (E14).

Machine translation is not an acceptable fix: a dropped "not" or a changed number in a first-aid or PPE statement is a safety failure.

## Who it is for

- **Primary:** pesticide handlers (mix, load, apply).
- **Secondary:** field workers, crew leaders and employers.
- **Conditions designed for:** no signal, gloves, glare, time pressure, limited English.

These personas are constructed from published evidence ([docs/03](docs/03-user-personas-and-user-journeys.md)). No interviews or user tests have been done.

## What it does

The worker app ships a prebuilt catalog of two real EPA products:

| Product | Label file | Content in the app |
|---|---|---|
| WILLOWOOD PARAQUAT CONCENTRATE, EPA Reg. 87290-35 (restricted use, DANGER) | `087290-00035-20220824.pdf`, accepted 2022-08-24 | 35 English safety statements (precautionary, PPE, first aid) with statement-level evidence crops. They are the English column of the bilingual supplement tables (pages 42–49, dated 2018-08-31), and each crop names that source document. The main label (pages 1–40) is available as a derived extract. Spanish for all 35 is pending human review, so none is shown |
| Lannate® LV INSECTICIDE, EPA Reg. 61842-55 | `061842-00055-20250729.pdf`, accepted 2025-07-29 | The label document only. Pages 3–33 have no usable text layer and are marked `OCR_REQUIRED` |

A worker can:

1. **Search** by product name, alternate brand name (for example "FBN Paraquat 3 SL", an active PPLS brand of 87290-35) or EPA registration number.
2. **Confirm identity explicitly.** Nothing is preselected. The worker ticks "the name matches the container" and "the registration number matches the container" before anything is downloaded.
3. **Download one label version** on purpose. The package and its files are verified by SHA-256 before anything is written to IndexedDB.
4. **Read each statement in English**, with the exact notice **"Sin traducción oficial disponible en esta guía."** where no approved Spanish exists, and the reason as a separate chip (for example "Pending human review").
5. **See it on the label:** open the statement's crop from its page in the label file, with its source document, page and hashes.
6. **Open the main label** as a disclosed derived extract of pages 1–40 (see below). Rendering in a PDF viewer has been checked in desktop Chrome only.
7. **Follow a registration transfer** such as `352-384 → 61842-55`, which is shown as a transfer with its date and previous company, never as an alias.

## What it does not do

- It does **not** translate labels, and it never generates, edits or machine-translates Spanish safety text.
- It does **not** provide a complete Spanish version of any label, and today it shows no Spanish safety statement at all.
- It does **not** compute re-entry intervals (REI), countdowns or "safe to enter" states (blocked by design, GATE-004).
- It does **not** replace the label, required training, the WPS central posting or the federally prescribed warning sign.
- It has **no camera/OCR scanning** in this build (typed entry only), **no audio**, and **no runtime server, analytics or LLM**.
- It makes no claim of EPA approval, regulatory compliance, certification or user validation.

## How Spanish can appear (and why none does yet)

Spanish safety text can reach a worker only through one of three governed pathways ([ADR-002](docs/architecture/ADR-002-VERIFIED-SPANISH-SOURCES.md)). Each has its own status and provenance and they are never merged into one "verified" flag or one coverage percentage:

- **A. Spanish in EPA-accepted labeling** for the exact product and label version, byte for byte, with an English–Spanish association confirmed by a person. This does not mean EPA reviewed or approved the Spanish wording.
- **B. EPA Spanish Translation Guide** (STGPL, 2nd ed., Dec 2024): a byte-identical human-VERIFIED entry, matched deterministically, and only after the G1 gate is PASS ([ADR-001](docs/architecture/ADR-001-CAPABILITY-SPECIFIC-GATES.md)).
- **C. Human translation** approved by an independent authorized reviewer for the exact statement and label version.

Current state: pathway A has 35 Paraquat candidates, all `HUMAN_REVIEW_REQUIRED`. Pathway B has 0 verified entries and G1 is INCOMPLETE. Pathway C has no approved translation. **The current worker package therefore publishes no pending Spanish safety translation.** The candidate Spanish exists only in restricted reviewer data (`data/review-candidates/`), and tests check that it never appears in worker packages.

## Architecture

```
EPA PPLS JSON + label PDFs ─┐
STGPL Guide (unverified) ───┤  pipeline/ev_pipeline (Python 3.11, build time only)
Reviewer decisions ─────────┘    ppls · labels · pdf · segment · evidence · match · translate · release
                                   │  validators (fail closed) → one-label packages + catalog
                                   ▼
                            app/public/data   (static files: index.json, packages, label PDFs, English crops)
                                   │
                                   ▼
                    app/ worker PWA (static; Vite + Preact + strict TypeScript)
                       PackageStore + RenderGuard → IndexedDB (idb) · service worker = app shell only

pipeline/ev_service (FastAPI + SQLite): internal review/publishing tool for operators. Not used by workers.
```

- **Build pipeline** (`pipeline/ev_pipeline`): PPLS access and label download, PDF extraction with `pdfplumber`, statement segmentation, evidence boxes and crops, a deterministic matcher with no network, clock or randomness, package building and validation.
- **Worker app** (`app/`): Vite 7, Preact, TypeScript (strict), `idb`, Workbox via `vite-plugin-pwa`. The app reads only published static files. It never calls EPA or the review service.
- **Review service** (`pipeline/ev_service`): FastAPI + SQLite. It has roles and separation of duties (a translator cannot approve their own submission), Argon2id passwords, CSRF protection and a hash-chained, append-only audit log. There are no default accounts.
- **Employer tooling** (`pipeline/ev_pipeline/employer`): a product reference list and printable QR companion cards, each marked as supporting material that does not replace required postings. It is tested but not part of the demo.
- **Kiro configuration** (`.kiro/`): the spec, steering (safety invariants I1–I12), hooks and agent definitions. See [docs/submission/KIRO-WRITEUP.md](docs/submission/KIRO-WRITEUP.md).

## Offline-first download and integrity

- The service worker precaches the **app shell only** (7 entries) and never caches `data/**` (DEC-026). The build fails if the precache manifest is anything else.
- The catalog `index.json` is fetched with `no-store`, checked against its `indexHash`, then kept in IndexedDB. A first launch with no connection says the catalog is not on the device yet. It does not claim a product is missing.
- A package is fetched **only after explicit confirmation**. Before anything is written to IndexedDB, the app checks:
  - the package content hash;
  - the label document's SHA-256 and byte length;
  - every evidence crop's SHA-256.

  Package, document and crops are committed in one transaction. Every read re-verifies them.
- Desktop Chromium evidence: the N4 browser test rejected a tampered extract with nothing stored. It also reloaded offline and reopened the saved product, crop and extract. This is browser emulation, **not a device test**.

## Source-document provenance

The Paraquat PPLS file (`087290-00035-20220824.pdf`, 995,406 bytes, SHA-256 `63e17076…`) holds two documents:

- the main label, document `087290-00035-20220824-main-2022-08-24`, dated 2022-08-24 (physical pages 1–40);
- a bilingual supplement, document `087290-00035-20220824-supplement-2018-08-31`, dated 2018-08-31 (pages 41–49), whose Spanish awaits human review.

The two are versioned separately. The app does not claim that the supplement's wording matches the 2022 main label.

Workers are never given that composite file. Instead:

- `scripts/build_derived_extract.py` writes a reproducible **derived extract of pages 1–40** with pypdf: 724,611 bytes, SHA-256 `b9cd360c…`. Each of its pages has the same content hash as the corresponding parent page, and no page 41–49 content is present.
- The package and UI call it "Main label — derived extract, pages 1–40 of the source PDF. Not an independently published EPA file." The package records the parent container hash and page range ([DEC-027](docs/20-open-decisions-and-risks.md)).
- Source documents name their container hash `containerSha256` and carry a separate `pageContentDigest` (a derived identifier, never an original-file hash). A bare `sha256` is rejected.
- Both validators (Python and TypeScript) reject a package whose offline document is a container holding reviewer-only material (`COMPOSITE_DOCUMENT`).
- Reviewers keep access to the bilingual page images and crops through the role-restricted review service. The composite PDF stays in the frozen G1 corpus.

## Statement-level evidence crops

- The 35 Paraquat statements come from the English column of the bilingual supplement's tables (pages 42–49). The supplement is a separately dated document (2018-08-31) inside the 2022 PPLS file. Each statement's evidence names it (`087290-00035-20220824-supplement-2018-08-31`) as the source document; none is attributed to the 2022 main-label pages.
- The reader's statement rows do not show the source document themselves; it appears in each statement's evidence view and on the confirmation page.
- Each Paraquat statement carries English-only evidence:
  - the table-cell box on the page (never a full-page box);
  - a PNG crop with its SHA-256;
  - its source document, page and container hash.
- Spanish crops and full bilingual pages are reviewer-only, and worker packages that contain them are rejected.
- Where the PDF text layer has unmapped glyphs, the English text shows a `(cid:120)` marker (15 of 35 statements, flagged `unmappedGlyphs` in the source packet). The crop shows what is actually printed, here a bullet. The text is kept verbatim rather than cleaned up.
- In N5, the text inside each of the 35 cell boxes was re-extracted from the PDF. It matched the published English word for word (line-break whitespace aside). That shows the package matches the text layer, not that the text layer matches the printed page, so the crop remains the reference.

## Registration transfers

- Relationships come only from explicit PPLS fields (`transfer_history`, brand-name fields, the record's own label files), never from similar names or shared active ingredients.
- `352-384 → 61842-55` is shown as a **registration transfer**: date 12 January 2023 (as given in PPLS), previous company CORTEVA AGRISCIENCE, LLC.
- Opening Lannate through that number requires a third acknowledgement, and nothing is preselected.
- Aliases that no relationship explains are shown as "relationship not verified". Ambiguous numbers list every candidate.

## Human review workflow

- Spanish candidates move through `HUMAN_REVIEW_REQUIRED`, then a first review, then an independent review, and adjudication where reviewers disagree.
- These steps are done by people with recorded qualifications in the review service. The software does not approve anything, and no agent may approve, verify or adjudicate (steering, "Human-only actions").
- Until a statement reaches an approved state, the worker sees English, the exact notice and a "Pending human review" chip.
- G1 (Guide pathway) additionally needs human gold annotation of 20 labels, human verification of Guide entries and a 100% human audit ([docs/16](docs/16-coverage-gate-protocol.md)).

## Test and validation results

Last full run: 2026-11-28 (N4). No application code changed after these runs; N5 added documentation and one browser check script.

| Check | Command | Result |
|---|---|---|
| Python suite | `python -m pytest pipeline/tests -q` (with `PYTHONPATH=pipeline`) | **798 passed, 1 skipped** (skip: no human-verified Guide entries exist) |
| TypeScript tests | `npm test` (in `app/`) | **62 passed** in 13 files |
| Production build | `npm run build` (typecheck + Vite build + precache check) | **Exit 0**, 7 shell-only precache entries |
| Browser E2E | `python app/e2e/n4_e2e.py` (desktop Chromium against `npm run preview`) | **Scenarios A–F PASS, 48 checks**, 0 requests to `*.epa.gov`, 9 screenshots. This test hashes the PDF the app would open but does not display it |
| PDF viewer check (N5) | `python app/e2e/pdf_viewer_check.py` (headless desktop Chrome 158) | The app's own button opened the saved extract in a new tab (`blob:` URL, `application/pdf`), and Chrome's viewer rendered it: the screenshot shows extract pages 1–2, EPA's 24 August 2022 letter. Only that first view was inspected. Phones untested |
| Source-data verifier | `python scripts/verify_accepted_sources.py` | **35/35 checks** |
| Safety scans | Spanish-literal guard; forbidden constructs (fuzzy matching, translation clients, REI timers) | Pass |

The first N4 browser run found a real bug: the TypeScript parser dropped registration relationships, so saved packages failed their hash check. It was fixed and a regression test was added. Details are in [reports/release/NEXT-RELEASE-BLOCKERS.md](reports/release/NEXT-RELEASE-BLOCKERS.md). Screenshots are in [docs/submission/screens/](docs/submission/screens/).

## Run it locally

Requirements: Python 3.11, Node.js 22 (tested with 22.17.1) and npm. For the browser test you also need Google Chrome or Playwright's Chromium.

```bash
# Python pipeline, review service and tests
python -m pip install -e "pipeline[dev]"
# Also required and not yet declared in pipeline/pyproject.toml:
python -m pip install pypdf pypdfium2 pillow reportlab fastapi uvicorn argon2-cffi numpy opencv-python-headless
PYTHONPATH=pipeline python -m pytest pipeline/tests -q          # Windows cmd: set PYTHONPATH=pipeline&& python -m pytest pipeline/tests -q

# Worker app
cd app
npm ci
npm test
npm run build
npm run preview                                                  # http://127.0.0.1:4173/

# Browser E2E (from the repository root, after npm run build; it starts and stops the preview server itself on port 4173)
python -m pip install playwright && python -m playwright install chromium
python app/e2e/n4_e2e.py
```

Catalog maintainers only: the published catalog is rebuilt deterministically with `python scripts/build_derived_extract.py` and then `python scripts/build_accepted_demo.py`. Tests assert that the committed `app/public/data` equals a fresh build. The internal review service is started with `PYTHONPATH=pipeline python -m ev_service.cli create-admin …` and then `serve` (see `pipeline/ev_service/cli.py`). It has no default accounts. It is covered by the Python suite but was not part of the N4 browser test.

## Repository map

| Path | Contents |
|---|---|
| `app/` | Worker PWA (Preact + TypeScript). `public/data/` holds the published catalog, packages, label documents and English crops. `e2e/n4_e2e.py` is the browser test; `e2e/pdf_viewer_check.py` is the N5 PDF viewer check |
| `pipeline/ev_pipeline/` | Build pipeline: PPLS, labels, PDF, segmentation, evidence, matching, packages, release |
| `pipeline/ev_service/` | Internal review/publishing service (FastAPI + SQLite) |
| `pipeline/tests/` | Python tests, including property-based tests (Hypothesis) and negation tests |
| `benchmark/g1/` | G1 benchmark: frozen 20-label corpus and annotation/audit tooling. No gold, no verified Guide entries, no audit verdicts exist |
| `data/` | Guide corpus (0 verified), source documents, statement evidence, registration relationships, restricted reviewer candidates |
| `reports/release/` | Source-candidate packets, release-blocker report, N4 output inventory |
| `docs/` | Engineering documentation 00–20, ADRs, Kiro evidence (`docs/kiro-evidence/`), submission material (`docs/submission/`) |
| `.kiro/` | Kiro spec (`specs/etiqueta-viva/`), steering, hooks and agent definitions |
| `scripts/` | Hook dispatcher and checks, catalog builders, verifiers |
| `reference/` | Preserved first-draft `.kiro/` configuration and the pre-migration frontend (reference only) |

## Hard rules (summary of [.kiro/steering/safety-and-content-rules.md](.kiro/steering/safety-and-content-rules.md))

- **A.** No machine translation of safety content.
- **B.** The English source is always visible.
- **C.** Unmatched statements get the exact notice, with the reason as a separate chip, never a Spanish guess.
- **D.** Never silently pick a product; transfers are shown explicitly.
- **E.** One label version per package; never merge versions.
- **F.** No offline claim before device tests pass.
- **G.** REI is a separate, blocked subsystem.

## Gate status

| Gate | Status |
|---|---|
| G1 coverage (≥60% of eligible statements, 0 negation errors, 0 false accepted translations, 20 labels, 100% human audit) | **INCOMPLETE.** The pipeline and frozen corpus exist and the benchmark runs. The result is not computable without human gold and verified Guide entries. A non-gating diagnostic suggests a PASS is unlikely (`benchmark/g1/results/g1-report.md`) |
| Path A associations (Paraquat 87290-35) | **PENDING** human review: 0 of 35 confirmed |
| Path C human translations | **None approved** |
| GATE-002 offline on devices | **NOT TESTED** on devices (desktop browser emulation only) |
| GATE-003 audio | **NOT STARTED** (no audio in the worker app) |
| GATE-004 REI | **BLOCKED by design** |
| G2 user validation | **OPEN** |

## Submission material

- [docs/submission/DEMO-SCRIPT.md](docs/submission/DEMO-SCRIPT.md): demo script with a 2:30 target, using working flows only. Timing and real-phone filming are PENDING.
- [docs/submission/screens/](docs/submission/screens/README.md): screenshots from the N4 and N5 browser runs, with captions.
- [docs/submission/DEVPOST.md](docs/submission/DEVPOST.md): project description draft.
- [docs/submission/KIRO-WRITEUP.md](docs/submission/KIRO-WRITEUP.md): how Kiro was used, with disclosure of other tools.
- [docs/submission/FINAL-SUBMISSION-CHECKLIST.md](docs/submission/FINAL-SUBMISSION-CHECKLIST.md): what is done and what is not.

## License

No license file has been added yet. Choosing and adding one is pending the project owner's decision (DEC-012 proposes Apache-2.0).

The repository also contains third-party material: EPA PPLS records, EPA's Spanish Translation Guide, and pesticide label files as distributed through EPA PPLS. EPA-authored material is generally a US federal work, but label text is written by each product's registrant. Reuse terms for that material have not been reviewed, and the owner should confirm them before the repository is made public.

## Competition constraints (from reports/kiroween-v3/stage-0 and docs/19)

- Submit by **Fri 2026-12-04 2:00 PM PT**.
- Kiro credits: request with ID check by **Tue 2026-12-01 12:00 PM PT**.
- Public GitHub repo with a visible OSI license.
- `/.kiro` at the repo root, **never git-ignored**.
- A working app URL, free and unrestricted until judging ends.
- Public demo video under 3 minutes, showing the app running on a phone.
- Kiro usage write-up, including the disclosure that the spec package was drafted outside Kiro ([docs/17 §0](docs/17-kiro-engineering-strategy.md)).

Current status of each item: [FINAL-SUBMISSION-CHECKLIST.md](docs/submission/FINAL-SUBMISSION-CHECKLIST.md).
