# 01 — Evidence and Traceability

Related: [reports/kiroween-v3/](../reports/kiroween-v3/README.md) · [02 PRD](02-product-requirements-document.md) · [20 decisions](20-open-decisions-and-risks.md)

Evidence ID families:
- **S1–S15**: Stage 0
- **E1–E27**: Stages 1–3
- **T1–T10**: Stage 4 live tests, 2026-11-25
- **V1–V12**: new verification for this package, 2026-11-26

Classes:
- **PRIMARY**: official source read directly
- **SECONDARY**: credible third party
- **INTERPRETATION**: reasoning from evidence
- **HYPOTHESIS**: untested

## 1. Evidence ledger

| ID | Source | Class | Date | Establishes | Does NOT establish | Requirements |
|---|---|---|---|---|---|---|
| S1, S2 | kiroween.devpost.com, /rules | PRIMARY | rules updated 2026-11-16 | Category definitions; 5 criteria at 20% each; submission rules; `/.kiro` at root, not ignored; OSI license; video < 3 min | How judges weigh Kiro features against each other | [19](19-demo-and-hackathon-submission.md), KIRO-* |
| S5 | kiroween.devpost.com/updates/47909 | PRIMARY | ~2026-11-23 | Judges' stated preferences (specs, steering and hooks shown; real problem; strong demo) | Scoring outcomes | [17](17-kiro-engineering-strategy.md) |
| E13 | epa.gov/pesticide-labels/bilingual-labeling | PRIMARY | updated 2026-10-13 | PRIA 5 Spanish deadlines through 2030-12-29 | How many labels already comply | FR-013, DEC-008 |
| E14 | epa.gov/pesticide-labels/accessing-spanish-pesticide-labels | PRIMARY | live 2026-11-25 | EPA access route is the PPLS Español tab; Spanish instructions "próximamente"; not all labels have Spanish | That workers fail to get information in practice | Product rationale; FR-001, FR-004 |
| E15 | DOL NAWS Report 17 (2021–22) | PRIMARY | 2023/24 | Language and literacy distribution of crop workers | Smartphone ownership; handler-specific literacy | Personas ([03](03-user-personas-and-user-journeys.md)), NFR-005 |
| E16 | EPA WPS revisions (2015) | PRIMARY | 2015-09 | 10k–20k poisonings/yr estimate | Current incidence; any causal link to label language | Impact framing only |
| E17 | regulations.gov EPA-HQ-OPP-2023-0270-0035 | PRIMARY (advocate statement) | 2023-08-21 | Stated needs: phone camera, offline, low literacy aids, QR, take-home copies, Indigenous languages, retaliation protection | **Demand for Etiqueta Viva itself.** Organisation count (33) came from automated extraction and has not been hand-counted | FR-002, FR-011, FR-015, FR-016, NFR-003, NFR-005 |
| E22 | pnash.deohs.washington.edu (Labels Now) | PRIMARY (university) | translations 2020–22 | 40 labels, offline, EN/ES "contextual", CC BY-NC-SA | Usage or adoption | Differentiation; corpus cross-check (DEC-012) |
| E23 | EPA PALM app page | PRIMARY | live | EPA's mobile app is for mitigation, not language | — | Differentiation |
| T1 | PPLS API `cswu/ppls/{regno}` | PRIMARY (live test) | 2026-11-25 | JSON, no auth, ~2–3 s latency | Rate limits; uptime SLA; CORS headers | DATA-001, DATA-007, DEC-010 |
| T2 | Label PDFs by API `pdffile` | PRIMARY (live test) | 2026-11-25 | Downloadable; a guessed filename returned 404 | Download speed bounds (one very slow) | DATA-002 |
| T3 | STGPL 2nd ed. PDF | PRIMARY (live test) | 2026-11-25 | Parseable by pdftotext; 3-column tables with templated blanks | Exact entry count | DATA-005 |
| T4 | grep of STGPL | PRIMARY (live test) | 2026-11-25 | No REI / Agricultural Use Requirements statements | — | FR-018, SAFE-013, DEC-006 |
| T5 | 6 RUP labels | PRIMARY (live test) | 2026-11-25 | No post-deadline stamped labels and no Spanish safety sections in the sample | Population-level compliance; Spanish-tab URLs (not seen) | Rationale; DEC-008 |
| T6 | Naive exact-match spike | PRIMARY (live test, crude) | 2026-11-25 | 25% (12/48) and 36% (10/28) on 2 labels, with naive segmentation | The G1 result | GATE-001 |
| V1 | kiro.dev/docs/steering.md | PRIMARY (vendor docs) | fetched 2026-11-26 | Front matter `inclusion: always|fileMatch|manual|auto`; `fileMatchPattern` string or array; `#[[file:…]]` references | — | [.kiro/steering](../.kiro/steering/) |
| V2 | kiro.dev/docs/specs.md, specs/feature-specs.md | PRIMARY | 2026-11-26 | `.kiro/specs/<name>/{requirements,design,tasks}.md`; EARS "WHEN … THE SYSTEM SHALL …"; Design-First allows porting external design docs | Exact task checkbox grammar beyond markdown lists | [.kiro/specs](../.kiro/specs/etiqueta-viva/) |
| V3 | kiro.dev/docs/specs/correctness.md | PRIMARY | 2026-11-26 | PBT extracted from EARS requirements; **IDE only**; PBT optional by default | — | KIRO-004 |
| V4 | kiro.dev/docs/hooks.md, hooks/types.md, hooks/actions.md, ide/whats-new-v1/hooks.md | PRIMARY | 2026-11-26 | `.kiro/hooks/<id>.json`, `"version":"v1"`; triggers `PostFileSave`, `PostTaskExec`, `PreTaskExec`, `PreToolUse`, `Stop`, …; exit code 2 blocks `PreToolUse`/`PreTaskExec`; JSON on STDIN | — | KIRO-003, [17](17-kiro-engineering-strategy.md) |
| V5 | kiro.dev/docs/mcp/configuration.md | PRIMARY | 2026-11-26 | Workspace MCP config at `.kiro/settings/mcp.json` with `mcpServers.{command,args,env}` | — | KIRO-005 |
| V6 | kiro.dev/docs/powers.md | PRIMARY | 2026-11-26 | Power = `plugin.json` + `skills/` + optional `mcp.json` (Agent Plugins spec) | Exact `plugin.json` field list (not shown; verify at task time) | KIRO-006 |
| V7 | kiro.dev/docs/crew/apps.md | PRIMARY | 2026-11-26 | `app.json` with `name`, `agents`, `skills`, `backend.entryPoint`, `ui.pages`, `minKiroCrewVersion`; most permissions advisory | — | KIRO-007 |
| V8 | PPLS API re-validation, `352-384` | PRIMARY (live test) | 2026-11-26 | Returns **one item with `eparegno` "61842-55"** (Lannate LV, transferred from Corteva 2023-01-12). `pdffiles[].epa_reg_num` mixes "352-384" and "61842-55" (29 files). Top-level `{items}`. 21 item keys. 1.9 s | That all transfers behave the same way | DATA-004, FR-004, SAFE-004, SAFE-005 |
| V9 | eCFR 40 CFR 170.409 (current) | PRIMARY | fetched 2026-11-26 | Sign: white background; "DANGER"/"PELIGRO", "PESTICIDES"/"PESTICIDAS" at top, "KEEP OUT"/"NO ENTRE" at bottom; red circle with upraised hand and stern face. Post ≤ 24 h before application; remain through the REI; remove within 3 days. "Worker entry is prohibited for the entire area while the signs are posted." Extra info (pesticide name, date) allowed if it does not detract | Whether a QR code counts as permitted "additional information" | SAFE-013, SAFE-014, FR-016, DEC-006, DEC-007 |
| V10 | eCFR 40 CFR 170.311 (current) | PRIMARY | 2026-11-26 | Central posting must include the SDS, product name, **EPA Reg. No.**, active ingredients, site, start/end times, REI duration. Displayed within 24 h after application, until ≥ 30 days after the REI. Safety info "in a manner that workers and handlers can understand" | That employers fail to comply | FR-001 rationale (the Reg. No. is on the posting), FR-015 |
| V11 | epa.gov STGPL page | PRIMARY | updated 2026-09-17 | Mentions 1st and 2nd editions only | That no newer edition is in preparation | A5, DEC-008 |
| V12 | PPLS API `100-60` (2026-11-25 session) | PRIMARY (live test) | 2026-11-25 | Returned item `83884-5` (inactive) through transfer history | — | DATA-004 |

## 2. Demand: what is and is not established
| Claim | Status |
|---|---|
| Farmworkers and handlers need Spanish-language access to label safety information | **Documented** (E13 legal mandate, E15 literacy, E17 advocates) |
| EPA's current access route is hard for workers to use | **Documented as a procedure** (E14); difficulty in practice = [INTERPRETATION] |
| Users would adopt **Etiqueta Viva** | **NOT established.** No interviews, no endorsements, no pilot. G2 open (DEC-002) |
| The concept is technically useful (enough coverage) | **NOT established.** G1 not run; T6 is a crude lower-bound spike |

## 3. Requirement → evidence traceability (key requirements)
| Requirement | Evidence | Class |
|---|---|---|
| SAFE-001 no machine translation | E17 (safety-critical audience), STGPL intro "true and accurate" (T3) | PRIMARY + INTERPRETATION |
| SAFE-004 product identity / FR-004 transfers | V8, V12 | PRIMARY |
| SAFE-005 version integrity / FR-005 | V8 (29 label files for one product), T5 | PRIMARY |
| SAFE-013 REI blocked | T4, V9 | PRIMARY |
| SAFE-014 companion ≠ sign | V9 | PRIMARY |
| FR-002 camera OCR | E17 ("using their smartphone camera") | PRIMARY |
| FR-011 / NFR-003 offline | E14 ("If you don't have WiFi or cell service…"), E17 | PRIMARY |
| NFR-005 large text, icons, audio | E15 (literacy), E17 ("symbols, colorful graphics, and even short videos") | PRIMARY |
| FR-015 printed sheet | E17 ("leaflets and cards"), V10 | PRIMARY |
| FR-016 QR companion card | E17 (QR on REI signs requested), V9 (sign content prescribed) → separate card | PRIMARY + INTERPRETATION |
| FR-013 coverage disclosure | T6, E13 | PRIMARY |
| GATE-001 G1 | stage-4 kill criterion, stage-7 G1 | Project decision (not an EPA rule) |
| DATA-002 never guess a PDF URL | T2 (guessed name → 404) | PRIMARY |

## 4. Conflicts and clarifications in the research (with resolutions)
| # | Research statement | Conflict / new evidence | Resolution |
|---|---|---|---|
| C-1 | stage-2 C6 card, stage-7 product row, stage-1 P11: "REI status", "REI field sign with QR codes", Crew App "REI-end messages"; stage-6 "time remaining" | Rule G; T4 (REI not in guide); V9 (entry prohibited while signs posted; sign content prescribed) | **Removed from MVP.** REI statements are shown as unmatched English + notice. QR goes on a *separate* companion card, never on the sign. Crew App gets no re-entry reminders. DEC-006, DEC-007 |
| C-2 | stage-2 C6 "→ latest stamped label" | Rule E; V8 (29 versions; old Reg. No. on containers after transfer) | Default to the **latest processed** version, always displayed, with mandatory user confirmation and access to other processed versions (FR-005) |
| C-3 | stage-4 T5 lists "Lannate LV 352-384, latest July 29, 2025" | V8: that file belongs to successor Reg. No. 61842-55 | Not a conclusion change (still no post-deadline label). Pipeline must record `epa_reg_num` per file (DATA-004) |
| C-4 | stage-2/7 "any label" capability | Static architecture serves only processed catalog products (DEC-010) | Messaging: "any registered label can be processed by the pipeline". The app serves catalog products only. Never claim in-app coverage of all labels |
| C-5 | stage-5 G2 "before final submission" vs stage-7 "problem-level demand already documented" | Not contradictory: problem-level ≠ product-level | Keep G2 as an open validation item; the submission must not claim product-level validation unless obtained (DEC-002) |
| C-6 | E17 "33 organisations" | Count came from an automated PDF extraction | Before citing "33" in the submission, hand-count it in the PDF (task 0.1.4) |
