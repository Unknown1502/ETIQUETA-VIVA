# 00 — Project Overview

Related: [01 evidence](01-evidence-and-traceability.md) · [02 PRD](02-product-requirements-document.md) · [07 architecture](07-system-architecture.md) · [16 G1 gate](16-coverage-gate-protocol.md) · [20 decisions](20-open-decisions-and-risks.md)

## 1. Problem (evidence IDs from reports/kiroween-v3 and [01](01-evidence-and-traceability.md))
| Fact | Evidence |
|---|---|
| 57% of US crop workers are most comfortable in Spanish; 34% cannot read English at all and 19% only "a little" | E15 (DOL NAWS 2021–22) |
| Spanish label sections are required on a staggered schedule. RUPs and agricultural Tox I were due 2025-12-29; agricultural Tox II 2027-12-29; all other products **2030-12-29** | E13 |
| EPA's documented route for workers is a 10-step English-only PPLS procedure. The Spanish instructions page says "enlace disponible próximamente". Not all labels have Spanish sections | E14 |
| In 6 sampled active RUPs, there was no PPLS-stamped label after the 2025-12-29 deadline and no Spanish safety sections in the 2025 labels | T5 |
| EPA estimate: 10,000–20,000 physician-diagnosed pesticide poisonings a year in the WPS workforce (dated 2015) | E16 |
| 33 farmworker organisations asked EPA for phone-camera access, offline access, low-literacy aids, and QR codes | E17 |
| The nearest existing app covers 40 labels (WA apple/pear) with "contextual" translations | E22 |

## 2. Product vision
For a registered product that has been processed into a package, a handler opens Etiqueta Viva on a phone, possibly with no signal, scans or types the EPA Reg. No., and confirms the product and label version. They then read and hear the label's safety statements in **official EPA-guide Spanish** wherever an exact or validated-template match exists. Each statement can be traced to its label page and guide section. Everything else is shown in English, clearly marked as untranslated.

**Central promise:** official EPA guide wording, easier to reach, verify and hear in the field, including offline for cached products.
**Never claimed:** a complete official Spanish translation of any label.

## 3. Scope
| In MVP | Out of MVP |
|---|---|
| Reg. No. entry; camera OCR with mandatory confirmation; catalog lookup including transfers | On-demand processing of arbitrary labels inside the app (needs a server; see [07](07-system-architecture.md) and DEC-010) |
| Safety-section viewer (guide-covered sections) | Directions for use; Agricultural Use Requirements translation |
| Exact and validated-template matching against STGPL 2nd ed. | Any machine or LLM translation |
| Audit view per statement | REI countdown, re-entry clearance, REI automation (Rule G, DEC-006) |
| Offline packages, **after** airplane-mode tests pass | Indigenous-language support (stated limitation, E15/E17) |
| Pre-generated Spanish audio, **after** an intelligibility review | Poison-control number display (unverified; DEC-020) |
| Employer: printable bilingual reference sheet, separate QR companion card, preload list (Phase 5, only if core done) | QR codes on the federally prescribed warning sign (DEC-007) |
| Kiro: specs, steering, hooks, PBT, MCP, Power; Crew App as stretch | Crew App reminders about re-entry |

## 4. Users
See [03](03-user-personas-and-user-journeys.md). Primary: **pesticide handler** (mixes, loads, applies; must read labels). Secondary: **field worker**, **crew leader**, **farm employer**. Personas are built from E15/E17 and regulation (V9, V10). **No user interviews have been conducted.**

## 5. Core functionality (journey → requirements)
1. Scan or type the Reg. No. (FR-001, FR-002)
2. Confirm candidates (FR-003, SAFE-004)
3. Identify the product, including transfer aliases (FR-004, DATA-004)
4. Choose the label version (FR-005, SAFE-005)
5. Load the cached package (FR-011, FR-014)
6. Browse safety sections (FR-006)
7. Read Spanish next to the English source (FR-007, SAFE-001/002)
8. Listen (FR-010, SAFE-017)
9. Inspect the source (FR-009, SAFE-012)
10. Unmatched statements show English plus the notice (FR-008, SAFE-003)

## 6. Limitations (stated in-app, FR-020)
1. Coverage is partial and per-label; it is disclosed per product (FR-013).
2. Only products in the build catalog are available. MVP catalog = G1 corpus + extensions (DEC-013).
3. The guide does not cover REI / Agricultural Use Requirements (T4).
4. A container may carry an older label than the latest one in PPLS (V8). The user must confirm the version.
5. Spanish only; no Indigenous languages.
6. Requires a smartphone; printed sheets are the partial mitigation for workers without one.

## 7. Major assumptions (each tracked in [20](20-open-decisions-and-risks.md))
| ID | Assumption | Status |
|---|---|---|
| A1 | Enough label safety sentences match STGPL exactly or by template to be useful (≥60%) | **Untested** → G1 |
| A2 | Handlers have Android/iOS smartphones able to run a PWA | [HYPOTHESIS]; E17 says many have smartphones but lack internet |
| A3 | The EPA PPLS API stays reachable for build-time refresh | Observed 200 OK on 2026-11-25/26 (T1, V8); no SLA |
| A4 | Pre-generated Spanish audio is intelligible to field users | **Untested** (DEC-003) |
| A5 | STGPL 2nd ed. remains the current edition during the hackathon | EPA page updated 2026-09-17, mentions 1st and 2nd ed. only (V11) |

## 8. Technical dependencies
EPA PPLS REST API (V8); EPA label PDFs (T2); STGPL PDF (T3); Python 3.11 build pipeline; static PWA (Vite + TypeScript + Preact); tesseract.js on-device OCR; a build-time TTS engine (DEC-003); static hosting (DEC-011). Details: [07](07-system-architecture.md), [08](08-data-sources-and-ingestion.md).

## 9. Gate status (2026-11-26)
| Gate | Status | Blocks |
|---|---|---|
| **G1** coverage | **INCOMPLETE** (pipeline run on the 20-label corpus; no human gold, 0 of 264 guide entries verified, so no coverage number exists). A non-gating automated diagnostic suggests the ceiling is far below 60%: see `benchmark/g1/results/g1-report.md` | All of Phases 1–6 |
| G2 user validation | OPEN | Submission claims about user demand for *this tool* |
| Offline claim | NOT TESTED | Any "works offline" statement |
| Audio review | NOT TESTED | Any audio in the demo |
| REI | BLOCKED by design | REI automation (permanently out of MVP) |
