# 02 — Product Requirements Document

Related: [00](00-project-overview.md) · [03 personas](03-user-personas-and-user-journeys.md) · [04 FR detail](04-functional-requirements.md) · [05 NFR](05-non-functional-requirements.md) · [14 SAFE detail](14-safety-security-and-privacy.md) · [08 DATA detail](08-data-sources-and-ingestion.md)

This file is the **canonical requirement register**. Detailed acceptance criteria live in the linked documents; IDs never change meaning once assigned.

## 1. Problem
The safety sections of most pesticide labels are English-only until PRIA 5 deadlines run out (2027–2030, E13). Most crop workers read little or no English (E15). EPA's worker access route is a desktop, English-language procedure (E14).

## 2. Opportunity
Three public federal artifacts can be combined deterministically to give official guide Spanish for many standard safety statements **today**, for any processed label:
- the PPLS API and label PDFs (T1, T2);
- the STGPL phrase tables (T3);
- the WPS central posting, which already lists the Reg. No. (V10).

## 3. Objectives (measurable; targets are proposals until tested)
| ID | Objective | Metric |
|---|---|---|
| OBJ-1 | Prove the core claim | G1: ≥60% end-to-end coverage, 0 negation errors, 0 false accepted translations ([16](16-coverage-gate-protocol.md)) |
| OBJ-2 | Fast field access | Reg. No. → safety screen ≤ 3 interactions after scan (NFR-001) |
| OBJ-3 | Offline for cached products | 100% pass of the airplane-mode test suite OFF-* ([15](15-testing-and-verification.md)) |
| OBJ-4 | Total auditability | 100% of displayed Spanish statements have an AuditRecord (SAFE-012) |
| OBJ-5 | Visible Kiro engineering | KIRO-001…008 evidence artifacts exist ([17](17-kiro-engineering-strategy.md)) |

## 4. Non-objectives
- Full-label translation.
- Directions-for-use translation.
- REI computation or re-entry clearance.
- Indigenous-language support.
- Replacing the label, the WPS posting, the SDS, or the prescribed sign.
- User accounts.
- Analytics on users.
- Any LLM at runtime.
- On-device processing of arbitrary PDFs (MVP).

## 5. Personas (detail in [03](03-user-personas-and-user-journeys.md))
P-HAN pesticide handler (primary) · P-WRK field worker · P-CRW crew leader · P-EMP farm employer.

## 6. Requirement register

### Functional (FR) — app behaviour. Details and acceptance criteria in [04](04-functional-requirements.md)
| ID | Requirement | Persona | Priority | Phase |
|---|---|---|---|---|
| FR-001 | Manual EPA Reg. No. entry with format validation | HAN, WRK | MUST | 3 |
| FR-002 | Camera capture with on-device OCR producing Reg. No. candidates | HAN | MUST | 3 |
| FR-003 | Explicit user confirmation of OCR candidates; no auto-selection | HAN | MUST | 3 |
| FR-004 | Product identification in the catalog, including transfer and distributor aliases, with identity fields shown separately | all | MUST | 3 |
| FR-005 | Label-version selection with accepted dates; latest processed is the default; confirmation required | HAN | MUST | 3 |
| FR-006 | Safety-section navigation in label order | all | MUST | 3 |
| FR-007 | Matched statement shown as Spanish (guide) + English source | all | MUST | 3 |
| FR-008 | Unmatched statement shown as English + "Sin traducción oficial disponible en esta guía." | all | MUST | 3 |
| FR-009 | Per-statement source inspection (label file/page ↔ guide entry/section/page) | HAN, EMP | MUST | 3 |
| FR-010 | Spanish audio for matched statements only | HAN, WRK | SHOULD (gated by audio review) | 4 |
| FR-011 | Offline package download, list, remove, storage usage | HAN, CRW | MUST (gated by offline tests) | 4 |
| FR-012 | Offline search of the cached catalog by Reg. No. and product name | HAN | MUST | 4 |
| FR-013 | Per-product coverage disclosure (matched / unmatched counts) | all | MUST | 3 |
| FR-014 | Clear handling of products not in the catalog or not downloaded | all | MUST | 3 |
| FR-015 | Printable bilingual reference sheet per product (companion material) | EMP, CRW | COULD | 5 |
| FR-016 | QR companion card, separate from the prescribed sign, opening a product in the app | EMP, CRW | COULD | 5 |
| FR-017 | Preload list: a crew leader shares a product set that workers' phones download | CRW | COULD | 5 |
| FR-018 | REI/Agricultural Use statements shown as unmatched English + notice; no countdown | all | MUST | 3 |
| FR-019 | Spanish-first UI chrome with an English toggle (UI only, not safety text) | all | MUST | 3 |
| FR-020 | Limitations screen ("La etiqueta es la ley") | all | MUST | 3 |
| FR-021 | Package staleness indicator (build date, PPLS check date) | all | MUST | 4 |

### Data and pipeline (DATA) — build-time behaviour. Detail in [08](08-data-sources-and-ingestion.md), [09](09-pdf-parsing-and-segmentation.md), [10](10-spanish-matching-engine.md)
| ID | Requirement | Phase |
|---|---|---|
| DATA-001 | Fetch PPLS product JSON; validate against the observed schema; store raw response + SHA-256 + timestamp | 0–1 |
| DATA-002 | Download label PDFs **only** via API `pdffile` names; store SHA-256 and size | 0–1 |
| DATA-003 | Snapshot manifest with a dataset version ID | 0–1 |
| DATA-004 | Resolve registration aliases (transfer history, per-file `epa_reg_num`, distributor numbers) | 1 |
| DATA-005 | Ingest STGPL into a guide corpus with stable entry IDs, section, page, EN, ES, template definitions | 0 |
| DATA-006 | Human verification record for every guide entry before use | 0 |
| DATA-007 | Network politeness: ≤1 request/s, 3 retries with exponential backoff, timeouts | 0–1 |
| DATA-008 | Provenance: input hashes, tool versions, schema versions on every artifact | 0–1 |
| DATA-009 | PDF text extraction with page number and bounding box per word | 0 |
| DATA-010 | Section detection for guide-covered sections | 0 |
| DATA-011 | Statement segmentation with confidence; difficult regions captured as `UNPARSED`, never dropped | 0 |
| DATA-012 | Deterministic matching producing MatchResult + AuditRecord | 0, 2 |
| DATA-013 | Product package build (canonical JSON, integrity hash) | 2 |
| DATA-014 | Audio asset generation keyed to guide entry + Spanish text hash | 4 |
| DATA-015 | Pre-release refresh check for newer PPLS label versions | 1, 6 |

### Safety (SAFE). Detail, severities and tests in [14](14-safety-security-and-privacy.md)
| ID | Requirement |
|---|---|
| SAFE-001 | Every displayed Spanish safety string comes from one governed pathway (ADR-002, steering I2, DEC-022): (A) byte-identical to the exact product/version Spanish source in EPA-accepted labeling, with a human-confirmed association; (B) byte-identical to a human-VERIFIED Guide entry or validated template instantiation, only with G1 PASS; or (C) a human translation approved by an independent authorized reviewer for the exact statement/version. Nothing is machine-generated. *(Originally Guide-only; extended by DEC-022.)* |
| SAFE-002 | The English source is reachable from every Spanish statement in ≤1 interaction and shown inline by default |
| SAFE-003 | Unmatched → English + exact notice text in every UI language; no Spanish generated. The reason may be shown as a separate status chip, but it never replaces or alters the notice (DEC-024) |
| SAFE-004 | Reg. No., product name, actives, label file, accepted date and status are separate fields; ambiguous identification requires user confirmation |
| SAFE-005 | A package's statements come from exactly one label file; that file and its accepted date are always displayed |
| SAFE-006 | Negation preserved (no match may add or remove a negation token) |
| SAFE-007 | Numbers and units preserved |
| SAFE-008 | PPE items keep their parent header and source order |
| SAFE-009 | Exposure-route instructions keep their route |
| SAFE-010 | Template slots pass strict typed validation, otherwise reject |
| SAFE-011 | Ambiguous matches (≥2 entries with different Spanish) are rejected |
| SAFE-012 | Every displayed match has an AuditRecord |
| SAFE-013 | No REI countdown, timer or re-entry clearance in any surface (MVP) |
| SAFE-014 | Companion materials never replace or modify the prescribed sign/posting; marked "Material de apoyo" |
| SAFE-015 | Staleness disclosure; warning when the package was built or checked > 30 days ago (proposed) |
| SAFE-016 | Package integrity hash verified before display; failure → refuse to display |
| SAFE-017 | Audio is bound to a guide entry and Spanish text hash; mismatch → no audio |
| SAFE-018 | Persistent disclaimer: the label is the legal authority |
| SAFE-019 | Any critical error in the regression corpus blocks release |

### Non-functional (NFR). Targets in [05](05-non-functional-requirements.md)
NFR-001 performance · NFR-002 OCR latency · NFR-003 offline · NFR-004 size budgets · NFR-005 accessibility · NFR-006 demo reliability · NFR-007 security/privacy · NFR-008 maintainability · NFR-009 deterministic builds · NFR-010 pipeline throughput · NFR-011 data freshness · NFR-012 browser support · NFR-013 Spanish UI review.

### Gates (GATE)
| ID | Gate | Doc |
|---|---|---|
| GATE-001 | G1 coverage gate | [16](16-coverage-gate-protocol.md) |
| GATE-002 | Offline claim gate: OFF-* suite passes on ≥2 real devices | [13](13-offline-pwa-and-audio.md) |
| GATE-003 | Audio gate: intelligibility review by ≥1 native Spanish speaker; 0 text/audio mismatches | [13](13-offline-pwa-and-audio.md) |
| GATE-004 | REI gate: any future REI feature requires DEC-006 closure with primary regulatory citations | [20](20-open-decisions-and-risks.md) |

## 7. User stories (selected; full EARS set in [.kiro/specs/etiqueta-viva/requirements.md](../.kiro/specs/etiqueta-viva/requirements.md))
| ID | Story | Acceptance (summary) |
|---|---|---|
| US-01 | As a handler holding a jug, I want to scan the Reg. No. so I don't have to type in gloves | OCR candidates ≤ NFR-002; a confirm screen always appears (FR-002/003) |
| US-02 | As a handler, I want the first aid and PPE in Spanish I can trust | Only Spanish from a governed pathway (ADR-002); source viewable (FR-007/009, SAFE-001) |
| US-03 | As a handler with no signal, I want it to work offline | Downloaded product opens in airplane mode (FR-011, GATE-002) |
| US-04 | As a worker who reads little, I want to hear it | Play per statement and per section (FR-010) |
| US-05 | As a crew leader, I want the crew's phones to have our products before going out | Preload list (FR-017) |
| US-06 | As an employer, I want a printable bilingual reference for the posting area | Sheet marked companion material (FR-015, SAFE-014) |
| US-07 | As anyone, I want to know what is *not* translated | Notice + coverage counts (FR-008/013) |

## 8. MVP definition
**MVP = Phases 0–4.** G1 PASS; FR-001…014, 018…021; DATA-001…015; all SAFE; GATE-002 and GATE-003 passed, or the related claims are removed. **Phase 5 (FR-015…017) only after the MVP is complete.**

## 9. Future features (not committed)
- On-demand processing service (DEC-010).
- Registrant-submitted Spanish sections as a preferred source when available in PPLS (E14).
- More languages only if an official source exists.
- REI features only through GATE-004.
- A guide-update watcher.

## 10. Product metrics (proposed; no analytics collected from users, per NFR-007)
Build-time only: catalog size; per-product coverage; aggregate coverage; critical errors (must be 0); package size; refresh age. Field-use metrics would require consent and are out of scope.

## 11. Known limitations
See [00 §6](00-project-overview.md). Coverage is partial; the catalog is finite; there is no REI help; Spanish only; a smartphone is required for the app.
