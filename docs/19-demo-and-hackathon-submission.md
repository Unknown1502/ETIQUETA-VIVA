# 19 — Demo and Hackathon Submission

Related: [reports/kiroween-v3/stage-0](../reports/kiroween-v3/stage-0-competition-intelligence.md) (S1–S5) · [17](17-kiro-engineering-strategy.md) · [18](18-deployment-and-operations.md)

Rules were re-read for this package from the Stage 0 capture of S1/S2 (rules updated 2026-11-16). **Re-check kiroween.devpost.com/rules on submission day** for changes.

## 1. Submission checklist (S1, S2, S4)
> **Status note, 2026-11-28 (N5):** the current status of every item below is tracked in [submission/FINAL-SUBMISSION-CHECKLIST.md](submission/FINAL-SUBMISSION-CHECKLIST.md). The table below is the original plan and is left unchanged.

| Item | Requirement | Owner | Status |
|---|---|---|---|
| Deadline | Fri **2026-12-04 2:00 PM PT**; no edits after | team | open |
| Category | **Frankenstein** (one category only) | team | proposed |
| Repo | Public GitHub; OSI license visible in About (DEC-012); `/.kiro` at root, **not** git-ignored | dev | open |
| Working app URL | Free, unrestricted until judging ends (2027-01-29); no login needed | dev | open |
| Text description | Features and functionality, including the stated limitations | PM | open |
| Video | < 3 min, public YouTube, shows the app running on a phone, no copyrighted music | team | open |
| Kiro write-up | IDE/CLI/Web/Crew, custom agents, hooks, specs, steering, MCP, PBT, powers. Include the honesty note ([17 §0](17-kiro-engineering-strategy.md)) | dev | open |
| Third-party data | EPA data = US federal works; PNASH content not included (DEC-012) | dev | open |
| Pre-existing work | Disclose: research reports and this documentation were created 2026-11-24…26 (within the Submission Period); no pre-Oct-30 code | team | open |
| Credits | Request with ID check by **Tue 2026-12-01 12:00 PM PT** | each member | open |
| Bonus (optional) | Best Kiro Crew App: separate repo; Social Blitz post #KiroweenHackathon26 at the start; Blog post mentioning Kiroween 2026 | team | optional |

## 2. Three-minute demo script (draft; times are targets)
> **Status note, 2026-11-28 (N5):** for the current build, use [submission/DEMO-SCRIPT.md](submission/DEMO-SCRIPT.md). Several rows below depend on things that do not exist yet: camera scanning, airplane mode (GATE-002 PASS), audio (GATE-003 PASS) and a G1 PASS result. They stay as the plan for a later build. Filming on a real phone is PENDING.

| Time | Shot | What is said or shown | Must be true before filming |
|---|---|---|---|
| 0:00–0:20 | Title over a real pesticide jug | Problem in three facts: 53% of crop workers read little or no English (E15); Spanish label sections required only by 2027–2030 (E13); EPA's Spanish instructions page says "enlace disponible próximamente" (E14, show screenshot) | Screenshot captured with date |
| 0:20–0:40 | Phone camera on the container | Scan → **two candidates** → confirm (shows we never guess) | E2E-03 passes |
| 0:40–0:55 | Transfer banner | If the demo product is the V8 case: "352-384 transferido a 61842-55". Version list with dates | IT-ALIAS-01 passes; product is in the catalog |
| 0:55–1:10 | **Airplane mode on** (show the status bar) | Reopen app; product opens | GATE-002 PASS |
| 1:10–1:40 | Primeros auxilios / Equipo de protección | Spanish large, English beneath; play audio | GATE-003 PASS for those assets |
| 1:40–1:55 | Tap **Fuente** | Label page + guide section/page + entry ID: "every Spanish sentence is EPA's own words" | Audit fields populated |
| 1:55–2:10 | An unmatched card | "Sin traducción oficial disponible en esta guía.": we refuse to invent | — |
| 2:10–2:30 | G1 result | Coverage % + 0 critical errors + human audit; one honest worst-case label | G1 **PASS** with real numbers |
| 2:30–2:55 | Kiro | Hook blocking a non-guide Spanish string (live or recorded); PBT counterexample found and fixed; `.kiro/` tree | Hook logs exist |
| 2:55–3:00 | Close | "La etiqueta es la ley. Etiqueta Viva helps you read it." | — |

Phase 5 employer features appear only if complete (one 10 s cut replacing part of 2:30–2:55).

## 3. Demonstration data
- **Products:**
  - The V8 transfer case (Lannate LV, 352-384 → 61842-55) for identification, **only if** its label is in the G1 corpus or the release catalog and passes validation.
  - One label with high coverage and one with low coverage from the G1 results.
- **Expected outputs:** **TBD from G1 results.** Do not write expected coverage numbers, Spanish strings, or audio before the pipeline produces and the audit approves them. After G1, fill a table here: `labelFileId | coverage | statements shown in video | entry IDs | audio asset IDs`.
- Physical container: needed for a real scan. If none of the corpus products can be obtained, scan a printout of the label page from PPLS and say so on screen ("label printed from EPA PPLS").

## 4. Recovery plan
| Failure during filming or live judging | Recovery |
|---|---|
| OCR fails in poor light | Switch to typed entry (FR-001). Mention it is a designed fallback |
| Phone storage evicted the package (iOS) | Second phone (Android) prepared identically |
| Hosting down | `npm run preview` on a laptop (18 §8) |
| Any wrong Spanish discovered | **Stop.** Do not film. Fix → regression → re-audit |

## 5. Text-description outline (Devpost)
1. Problem (E13–E15, E17 with citations).
2. What it does / does not do (limitations verbatim from FR-020).
3. How it works (three federal artifacts stitched together: Frankenstein).
4. Verification (G1 numbers, audit method).
5. Safety design (Rules A–G).
6. Kiro usage summary (link to the write-up).
7. What's next.

Claims must stay within [01 §2](01-evidence-and-traceability.md). **No** "validated with farmworkers" unless G2 actually happens.
