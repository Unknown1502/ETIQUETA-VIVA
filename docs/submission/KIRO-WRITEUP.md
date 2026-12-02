# How Kiro was used to build Etiqueta Viva

This write-up describes only the Kiro usage that the repository's records support. Where something was configured but never observed working, it says so.

## Disclosure: which tools did what

- **Documentation and first-draft spec, drafted outside Kiro.** `docs/17-kiro-engineering-strategy.md` §0 records: "This spec package was drafted **outside Kiro**, by another AI coding assistant, on 2026-11-26, and is imported into Kiro." It also says not to present imported documents as Kiro-generated. DEC-018 records the disclosure requirement.
  - The first-draft `.kiro/` configuration is preserved unchanged in `reference/opus-kiro-config-original/`.
- **Claude Code** produced the repository audit and the source-candidate packet, according to the project owner.
  - The packet's own README (`reports/release/source-candidates/README.md`) states: "Produced: 2026-11-27 by Claude Code (not Kiro), as isolated input for the Kiro integration lead."
  - Its 35 Paraquat row candidates are tagged `proposedBy: two-column table row (machine, unverified)`, and all are `HUMAN_REVIEW_REQUIRED`.
- **Research baseline:** `reports/kiroween-v3/` is a protocol run dated 2026-11-25. Its authorship is not recorded in the repository, and it is not claimed for Kiro.
- **Kiro (Kiro IDE agent sessions)** did the subsequent implementation and milestone-driven engineering:
  - the M1 validation milestone and milestones N1–N4, recorded in `reports/release/NEXT-RELEASE-BLOCKERS.md`;
  - this N5 submission preparation and its reconciliation.
- **Done by no tool:** the human-only actions defined in the steering. No Guide entry has been marked VERIFIED, no English–Spanish pairing has been approved, no gold annotation or audit verdict exists, and G1 has not been marked PASS.

## What Kiro did, item by item

`docs/17` §0 asks the write-up to show what Kiro itself did, and `docs/19` lists the Kiro features to cover.

| Item | Used? | Evidence |
|---|---|---|
| Kiro IDE | Yes | Agent chat sessions with the workspace spec, steering and hooks. Version 1.5.11 is recorded in `docs/kiro-evidence/configuration-verification.md` |
| Specs | Yes | `.kiro/specs/etiqueta-viva/` was imported, then revised in Kiro (see "Spec" below) |
| Requirements analysis (Specs pane, Analyze Requirements) | No | Recorded as BLOCKED in `configuration-verification.md`. No `analyze-requirements-*.md` exists in `docs/kiro-evidence/` |
| Task execution from the Specs pane | No | No `PreTaskExec` payload was ever captured. The work was done in agent chat sessions on written milestone instructions |
| Steering | Yes | Six files in `.kiro/steering/` (see "Steering" below) |
| Hooks | Yes, for `PostFileSave` and `Stop` | 524 Kiro-delivered runs by 2026-11-28 11:17:36 UTC (see "Hooks" below). Task-level hooks were never observed |
| Custom agents | Defined, not used | Five agents in `.kiro/agents/`. On 2026-11-26 the session could not invoke them ("not found in registry") |
| Property-based testing | In the code, not as a Kiro feature | Hypothesis property tests exist in `pipeline/tests/`. There is no record that a Kiro-specific property-testing feature was used |
| MCP | No | No `.kiro/settings/mcp.json`; the `mcp/` folder planned in `tasks.md` does not exist |
| Powers | No | The `power/` folder planned in `tasks.md` does not exist |
| Kiro CLI, Kiro Web, Kiro Crew | No | No record of use. The Crew App in `docs/17` §8 was a stretch goal and was not built |

## Spec

`.kiro/specs/etiqueta-viva/` holds `requirements.md`, `design.md` and `tasks.md`. They were imported from the first draft and revised in Kiro IDE 1.5.11.

- `tasks.md` keeps the original Phase 0–6 plan as history and adds "2026-11-27 execution slices" P0–P9.
  - Each slice names its capability gate, its dependencies and the evidence that completes it.
  - The slices supersede the earlier global-gate wording, per ADR-001.
- Human-only completion items are listed as PENDING in the spec itself: Guide verification, G1 gold and audit, official-label association confirmation, translator approvals, native Spanish UI review, audio approval and device airplane-mode tests.
- 5 of the 61 task checkboxes are ticked (Phase 0 tooling). The later milestones were issued as instructions in chat and closed with written reports and test runs, not by ticking tasks. The checkboxes were not back-filled.

## Steering

Six steering files in `.kiro/steering/`, plus `AGENTS.md` at the root, which repeats the non-negotiable invariants.

| File | Inclusion | Role |
|---|---|---|
| `safety-and-content-rules.md` | always | Invariants I1–I12, rules A–G, human-only actions, claims discipline |
| `product-context.md` | always | Users, scope, gate status, what the product must never claim |
| `architecture.md` | always | Module boundaries (pure matcher, I/O only in named modules), data flow, no runtime server/LLM/analytics |
| `implementation-workflow.md` | always | Before, during and after each task; failure handling ("fix the cause, do not weaken the check") |
| `coding-and-testing-standards.md` | fileMatch (Python, TS, schemas) | Determinism, test naming for property tests, negation markers, Spanish-literal pragma |
| `data-provenance.md` | fileMatch (data, pipeline I/O modules) | Source records and hashing rules |

**How it showed up in the work.** In the N1–N5 sessions the agent received these files as workspace rules. That is a session observation; no repository file records it. `configuration-verification.md` (2026-11-26) recorded steering loading as NOT VERIFIED in fresh-context probes. That record is kept unchanged, and the dated follow-up (`docs/kiro-evidence/hook-evidence-follow-up-2026-11-28.md`) does not change that finding. The behaviour the rules required is visible in the records:

- The exact notice "Sin traducción oficial disponible en esta guía." was kept unchanged when an addendum proposed replacing it. The conflict with invariant I8 was escalated, and the product owner decided it as DEC-024 (notice kept; reason shown as a separate chip).
- No agent marked a Guide entry VERIFIED, approved a pairing or recorded a G1 decision. Every milestone report lists the pending human work as PENDING.
- Spanish interface strings are flagged for native-speaker review (NFR-013), and no Spanish safety text was written.
- There is no "works offline" claim. Offline results are labelled as desktop-browser emulation.

## Hooks

Seven hook files in `.kiro/hooks/` define nine hooks. Each calls `python scripts/kiro_hook.py <check>`, which runs `scripts/kiro_checks.py` and appends one JSON line to `docs/kiro-evidence/hook-runs.log`. The line records `"stdin": true` when the script received an event payload, and `false` for a command-line run with no payload.

From the log, as of 2026-11-28 11:17:36 UTC (564 entries). The full reconciliation is in `docs/kiro-evidence/hook-evidence-follow-up-2026-11-28.md`.

| Hook (trigger) | Kiro-delivered runs | Result |
|---|---:|---|
| `spanish-literal-guard-on-save` (PostFileSave) | 423 | all pass |
| `engine-tests-on-save` in collection-only mode, logged as `tests-on-save` (PostFileSave) | 40 | all pass |
| `engine-tests-on-save` in its original mode, logged as `tests-engine` (PostFileSave), 2026-11-27 09:47–13:41 UTC | 49 | 35 fail, 14 pass |
| `stop-safety-scan` (Stop) | 12 | all pass |
| `negation-safety-on-save`, `guide-provenance-on-save`, `g1-results-integrity-on-save` (PostFileSave) | 0 | not observed |
| `g1-gate-before-task` (PreTaskExec), `task-completion-checks` and `g1-regression-after-task` (PostTaskExec) | 0 | not observed; no spec task was run from the Specs pane |
| **Total** | **524** | Kiro-delivered runs from 2026-11-27 08:49 to 2026-11-28 11:17 UTC, plus 40 manual runs |

- **Both records stand.** `configuration-verification.md` (2026-11-26) found that `PostFileSave` hooks had not fired, and that was true then. From 2026-11-27, the log and the four payload files in `docs/kiro-evidence/payloads/` show Kiro delivering `PostFileSave` and `Stop` events: each payload names the event and the Kiro session ID. Why the hooks did not fire before 2026-11-27 is not established.
- **The log keeps growing.** Kiro appends a `Stop` entry at the end of each agent turn, so later counts will be higher. The counts above are a dated snapshot.
- **Why the engine-tests hook changed:** it originally ran engine tests on every save. During M1 it was changed to collect tests without running them, after a test run was found to rewrite a protected data file. The full suite moved to milestone runs, and a session guard (`pipeline/tests/conftest.py`) now fails any test run that changes protected evidence (NEXT-RELEASE-BLOCKERS §2).
- **Manual runs:**
  - The task-level checks were run by hand at milestones (`task-completion-checks`: 7 pass, 4 fail in the log).
  - Before hooks fired, a hand-run Spanish-literal guard found a Spanish-looking regex literal in `segment/sections.py`, which was fixed with the documented pragma.
  - The N5 checks at 11:14 UTC added 5 manual entries. After that, checks called `scripts/kiro_checks.py` directly, which writes nothing to the log.

## Custom agents

`.kiro/agents/` defines five role agents: EPA data engineer, PDF parsing engineer, matching/verification engineer, PWA offline engineer, and a read-only safety QA reviewer. On 2026-11-26 they could not be invoked from the session ("not found in registry", `configuration-verification.md`). They were not used for the M1–N5 work, which was done in the main agent session.

## Decision records

- `docs/20-open-decisions-and-risks.md` holds DEC-001 to DEC-027, each with evidence, options, recommendation, owner, status and release impact. Its header records who decided them:
  - DEC-021 to DEC-023: decided by the product owner's execution directive of 2026-11-27;
  - DEC-024 and DEC-026: decided, and DEC-025 deferred, by the product owner's N1 instruction, with the note "The agent recorded these decisions; it did not make them.";
  - DEC-027: decided by the product owner's N4 instruction.

  Several earlier entries, including DEC-012 (license) and DEC-018 (disclosure), are still PROPOSED.
- `docs/architecture/` holds ADR-001 (capability-specific gates), ADR-002 (three Spanish source pathways that are never merged) and ADR-003 (frontend standards), each accepted by product-owner directive on 2026-11-27.
- Examples that shaped the code:
  - DEC-024: exact notice plus a reason chip;
  - DEC-026: the service worker precaches the app shell only, and the build fails otherwise;
  - DEC-027: workers get a verified derived extract of pages 1–40, never the composite PDF that also holds the pending bilingual supplement.

## Implementation workflow and milestones

Each milestone was a written instruction from the product owner. The agent worked under the implementation-workflow steering:

- read the task;
- check gates (the G1 result file is read before any Guide-related work);
- make small, scoped changes;
- run the listed tests and read their exit codes;
- report files, commands, results and blockers, with human work marked PENDING.

| Milestone | Scope | Recorded evidence |
|---|---|---|
| M1 (2026-11-27) | Test isolation, review-service defect fixes, build recovery | Full Python suite 754 passed, 1 skipped. Two real service defects fixed: a request-ID collision that returned HTTP 500, and a review that could overwrite an independent review |
| N1 (2026-11-27) | DEC-024–026; reason chips; shell-only service worker with a build guard | Build exit 0; Vitest 47 passed; focused pytest 173 passed (closeout) |
| N2 (2026-11-28) | Statement-level evidence: 35/35 English and Spanish cell boxes, 70 crops and 8 page images; worker restrictions; page-content digests | Builder exit 0; all 78 images re-hashed; Spanish crops restricted to reviewers |
| N3 (2026-11-28) | Typed registration relationships from explicit PPLS fields only | Build exit 0; Vitest 59 passed; focused pytest 179 passed |
| N4 (2026-11-28) | Derived pages 1–40 extract, catalog rebuild, evidence in packages, field corrections, browser test A–F | Full pytest 798 passed, 1 skipped; Vitest 62 passed; build exit 0; Playwright 48 checks, scenarios A–F PASS; verifier 35/35 |
| N5 (2026-11-28) | Submission preparation and its reconciliation against `docs/19`: README, demo script, Devpost draft, this write-up, checklist, `.gitignore`, screenshot captions, hook-evidence follow-up | No application code or data changed. Added one browser check, `app/e2e/pdf_viewer_check.py` (the extract rendered in desktop Chrome's PDF viewer). Secret, link and claim checks passed |

## Testing and validation

- **Python:**
  - 798 tests passed and 1 skipped. The skip is the round-trip test for verified Guide entries, and none exist.
  - 10 named property tests (`test_PBT_MATCH_01…05`, `test_PBT_NORM_01…03`) and 17 `@given` property tests use Hypothesis.
  - 15 tests carry the `negation` marker (invariant I4).
- **TypeScript:** 62 Vitest tests in 13 files. They include a regression test that every published package validates and survives the store round trip.
- **Browser:**
  - `app/e2e/n4_e2e.py` runs scenarios A–F in Chromium against `npm run preview`. It blocks and counts `*.epa.gov` requests (0 seen) and writes 9 screenshots to `docs/submission/screens/`.
  - It hashes the PDF the app would open but does not display it. `app/e2e/pdf_viewer_check.py` (N5) does: the extract rendered in headless desktop Chrome 158. Phone browsers are untested.
- **Reproducibility:** tests check that the committed catalog equals a fresh deterministic build, and that the extract's page hashes match the parent PDF.
- **Bugs the checks caught:**
  - The first N4 browser run found that the TypeScript parser dropped registration relationships. Every real download then failed its content-hash check: a fail-closed error, now fixed and covered by a regression test.
  - An M1 full-suite run exposed an HTTP 500 caused by a request-ID collision in the review service.

## Safety invariants in code

The invariants (I1–I12) are enforced by code and tests, not only stated:

- **No Spanish on a non-approved status:**
  - both validators (Python `validate_package`, TypeScript `validatePackage`) reject it;
  - the worker `RenderGuard` re-checks every Spanish string's hash and source before display.
- **No unsafe evidence or documents for workers:** the validators also reject reviewer-only evidence, a container PDF that holds reviewer-only material (`COMPOSITE_DOCUMENT`), and source documents with an unnamed `sha256`.
- **Source and test scans:**
  - a Spanish-literal guard over Python and TypeScript sources;
  - a forbidden-construct scan for fuzzy matching, translation clients and REI timers;
  - a test-session guard that fails if protected evidence (G1 corpus, reviewer candidates, source documents and evidence, published catalog) changes.
- **Human-only boundaries** are written into the steering, `AGENTS.md` and the spec, and every milestone report lists those items as PENDING rather than done.

## Limits of this evidence

- Hook firing is evidenced for `PostFileSave` and `Stop` only. Task-level hooks were never observed.
- Steering delivery in the N1–N5 sessions is a session observation, not a logged record.
- The five custom agents are defined but were not exercised.
- Analyze Requirements, MCP, Powers, Kiro CLI, Kiro Web and the Crew App were not used.
- No Kiro feature was used to produce or approve Spanish safety content. None may be.
