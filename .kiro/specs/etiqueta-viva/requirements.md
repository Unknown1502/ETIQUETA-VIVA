# Requirements Document

## Introduction

Etiqueta Viva is an offline-first, source-verifiable companion for official EPA pesticide labels. It always preserves the original English. Spanish safety content is displayed only through one of the three governed pathways in ADR-002: an exact official product/version Spanish source with human-confirmed association; a human-VERIFIED EPA Spanish Translation Guide entry/template under the G1 capability gate; or a human translation independently reviewed and authorized for the exact source/version. Unavailable, pending, ambiguous, rejected and stale records remain English-only.

The app is offline-capable by design (device verification pending), and every displayed statement is auditable. It never uses an LLM or machine translation to produce or modify pesticide safety Spanish.

**Provenance of this spec.** The first draft was written outside Kiro (Design-First import, see `docs/17-kiro-engineering-strategy.md` §0). It was then audited and revised in a Kiro IDE 1.5.11 session: Requirements 18–21 and the traceability matrix were added, and Requirement 17 was corrected. The original is preserved in `reference/opus-kiro-config-original/`. Kiro's **Analyze Requirements** action has **not** been run on this spec; that is a manual step in the IDE (task 0.0).

Each requirement references the canonical register in `docs/02-product-requirements-document.md` (FR-, DATA-, SAFE-, NFR-, GATE-, KIRO- IDs). Evidence IDs (E*, T*, V*) refer to `docs/01-evidence-and-traceability.md`.

Glossary:
- **Guide entry**: one English/Spanish phrase pair from the STGPL.
- **VERIFIED**: human-checked per DATA-006.
- **Eligible statement**: a statement in a guide-covered label section.
- **Package**: the per-label-file JSON consumed by the app.
- **REI**: restricted-entry interval.

## Requirements

### Requirement 1: G1 coverage gate (GATE-001)
**User Story:** As the product owner, I want an honest measurement of how much of real labels the guide can cover, so that we stop early if the core promise fails.

#### Acceptance Criteria
1. WHEN the G1 corpus is selected THE SYSTEM SHALL record 20 agricultural label files, with ≥ 10 having DANGER or WARNING on the label, in `benchmark/g1/corpus/manifest.json` with SHA-256 per PDF, before any annotation exists.
2. WHEN `ev bench g1` runs THE SYSTEM SHALL compute end-to-end coverage with all human-annotated eligible statements as the denominator, including statements the parser failed to extract.
3. WHEN `ev bench g1` runs THE SYSTEM SHALL separately report extraction recall, attainable ceiling, match precision, critical errors, negation errors, template errors, per-label and per-section coverage, and a label-bootstrap 95% interval.
4. IF any accepted match is audited as a critical error OR any negation error exists THEN THE SYSTEM SHALL set the decision to NO_GO regardless of coverage.
5. IF the human audit of accepted matches or the gold review is incomplete THEN THE SYSTEM SHALL set the decision to INCOMPLETE.
6. WHEN coverage ≥ 0.60 AND criticalErrors = 0 AND negationErrors = 0 AND the audit is complete THE SYSTEM SHALL set the decision to PASS and write `g1-results.json` and `g1-report.md`.
7. WHILE the G1 decision is not PASS THE SYSTEM SHALL block worker publication of Guide-derived Spanish and Guide matching coverage/error claims. It SHALL continue to allow independent EPA ingestion, identity, PDF provenance, English-only UI, source-review infrastructure, offline integrity work and employer tooling under ADR-001.

### Requirement 2: EPA data acquisition and provenance (DATA-001, 002, 003, 007, 008, 015)
**User Story:** As an engineer, I want every label and product record to be traceable to an exact EPA response, so that any displayed statement can be audited.

#### Acceptance Criteria
1. WHEN fetching a product THE SYSTEM SHALL call `GET https://ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}` and store the raw response with SHA-256 and fetch time.
2. IF the response lacks `items`, `eparegno`, or valid `pdffiles` entries THEN THE SYSTEM SHALL raise SCHEMA_DRIFT_ERROR and exclude the product.
3. WHEN downloading a label THE SYSTEM SHALL only use a `pdffile` value present in the stored, validated response, and SHALL refuse any other file name.
4. THE SYSTEM SHALL rate-limit EPA requests to ≤ 1 per second, retry 429/5xx/timeouts up to 3 times with exponential backoff, and never retry 404.
5. WHEN a snapshot is written THE SYSTEM SHALL record a dataset version, tool versions, and input hashes in `manifest.json`.
6. WHEN preparing a release THE SYSTEM SHALL list catalog products with newer PPLS label versions in a refresh report.

### Requirement 3: Registration aliases and product identity (DATA-004, FR-004, SAFE-004)
**User Story:** As a handler whose container shows an old registration number, I want the app to tell me the product was transferred, so that I open the right label.

#### Acceptance Criteria
1. WHEN building the catalog THE SYSTEM SHALL map each product's current `eparegno`, every `transfer_history.previous_eparegno`, and every distinct `pdffiles[].epa_reg_num` to the product.
2. WHEN a user confirms a number equal to a previous registration THE SYSTEM SHALL show the transfer (old number, new number, date) and require confirmation.
3. IF a number maps to two or more products THEN THE SYSTEM SHALL list all of them with none preselected.
4. THE SYSTEM SHALL display Reg. No., product name, company, status, and active ingredients as separate labelled fields.
5. WHEN a product status is not Active THE SYSTEM SHALL show the status and status date prominently.

### Requirement 4: Guide corpus ingestion and verification (DATA-005, DATA-006)
**User Story:** As a safety reviewer, I want every guide phrase verified by a human before use, so that parsing errors cannot reach users.

#### Acceptance Criteria
1. WHEN ingesting the STGPL PDF THE SYSTEM SHALL produce entries with a stable `entryId`, section, page, English, Spanish, and SHA-256 of each side.
2. IF the counts of English and Spanish quoted phrases in a table row differ THEN THE SYSTEM SHALL mark the entry NEEDS_MANUAL.
3. THE SYSTEM SHALL load only entries with verification status VERIFIED into the matcher index.
4. WHEN identical normalized English maps to different Spanish THE SYSTEM SHALL mark the key AMBIGUOUS_IN_GUIDE and never match it.
5. THE SYSTEM SHALL keep templates inactive until their instantiation rule is marked verified.

### Requirement 5: PDF extraction and segmentation (DATA-009, 010, 011)
**User Story:** As an engineer, I want label text split into statements with page references and nothing silently dropped, so that coverage numbers are honest.

#### Acceptance Criteria
1. WHEN extracting a label THE SYSTEM SHALL record page number and bounding box for each word.
2. THE SYSTEM SHALL classify EPA acceptance-letter pages as LETTER and exclude them from statements.
3. WHEN a guide-covered section header is found THE SYSTEM SHALL assign the following statements to that section instance until the next recognised header.
4. THE SYSTEM SHALL preserve list-header links for list items and route links for first-aid instructions.
5. IF text cannot be placed into statements THEN THE SYSTEM SHALL emit an UNPARSED region with page and text, and SHALL NOT drop it.
6. IF a label page has no text layer THEN THE SYSTEM SHALL mark the label NO_TEXT_LAYER and exclude it from the catalog.

### Requirement 6: Deterministic matching (DATA-012, SAFE-001, 006–011)
**User Story:** As a handler, I want any Spanish I see to be the EPA's own wording for exactly the sentence on my label, so that I can trust it.

#### Acceptance Criteria
1. WHEN a statement's normalized key equals the key of exactly one distinct VERIFIED Spanish entry THE SYSTEM SHALL return MATCHED_EXACT with that entry's Spanish verbatim.
2. WHEN k consecutive statements in one block together equal a k-sentence entry THE SYSTEM SHALL return MATCHED_EXACT_SPAN for those statements.
3. WHEN exactly one verified template fully matches with valid slots THE SYSTEM SHALL return MATCHED_TEMPLATE.
4. IF a statement only contains an entry plus extra words THEN THE SYSTEM SHALL return UNMATCHED_PARTIAL with no Spanish.
5. IF negation tokens, numbers, or units differ between the statement and the filled entry THEN THE SYSTEM SHALL reject the match.
6. IF a statement's route conflicts with a route-prefixed entry THEN THE SYSTEM SHALL reject the match.
7. IF two or more candidate entries have different Spanish THEN THE SYSTEM SHALL return UNMATCHED_AMBIGUOUS.
8. WHEN a statement is in Agricultural Use Requirements or Directions for Use THE SYSTEM SHALL return OUT_OF_GUIDE_SCOPE.
9. THE SYSTEM SHALL produce identical results for identical inputs regardless of guide load order.

### Requirement 7: Audit records and packages (DATA-013, SAFE-005, 012, 016, NFR-009)
**User Story:** As an auditor, I want each displayed Spanish sentence linked to its exact sources, so that I can verify it independently.

#### Acceptance Criteria
1. WHEN a result is MATCHED_* THE SYSTEM SHALL attach an audit record with label file, label SHA-256, page, source English, guide edition, section, page, entry ID, and engine and corpus versions.
2. IF a package would contain statements from more than one label file THEN THE SYSTEM SHALL fail the build with exit code 6.
3. THE SYSTEM SHALL serialise packages as canonical JSON and include `integrity.canonicalSha256`.
4. WHEN packages are built twice from the same inputs THE SYSTEM SHALL produce byte-identical files.
5. IF any worker package carries Spanish outside the eligible source-specific statuses and provenance rules in ADR-002, or carries Guide Spanish while G1 is not PASS, THEN THE SYSTEM SHALL fail the build.

### Requirement 8: Registration number entry and camera OCR (FR-001, 002, 003)
**User Story:** As a handler wearing gloves, I want to scan the registration number and confirm it, so that I reach the right product quickly without typing.

#### Acceptance Criteria
1. WHEN a user types a number THE SYSTEM SHALL normalise separators and leading zeros and validate it against `^\d{1,6}-\d{1,5}(-\d{1,6})?$`.
2. IF the input is a state SLN number THEN THE SYSTEM SHALL show that SLN numbers are not supported.
3. WHEN the user taps Escanear THE SYSTEM SHALL run OCR on the device without uploading the image.
4. WHEN OCR completes THE SYSTEM SHALL show all valid-format candidates on a confirmation screen, with none preselected if there are two or more.
5. IF camera permission is denied or OCR assets are unavailable offline THEN THE SYSTEM SHALL offer manual entry.

### Requirement 9: Product, version and freshness display (FR-004, 005, 021, SAFE-005, 015)
**User Story:** As a handler, I want to see which label version I'm reading and how old the data is, so that I can compare it with my container.

#### Acceptance Criteria
1. THE SYSTEM SHALL list processed label versions with accepted date and printed registration number, newest first.
2. WHEN a version is chosen THE SYSTEM SHALL require a confirmation tap before showing statements.
3. WHILE statements are displayed THE SYSTEM SHALL show the label file name and accepted date.
4. WHEN the package build date or PPLS check date is older than 30 days THE SYSTEM SHALL show a staleness banner.

### Requirement 10: Statement display and source inspection (FR-006, 007, 008, 009, 013, SAFE-002, 003)
**User Story:** As a worker with limited English, I want large Spanish text where it exists and a clear notice where it doesn't, so that I know what I can rely on.

#### Acceptance Criteria
1. THE SYSTEM SHALL show safety sections in label order, with first aid reachable in one tap from the product screen.
2. WHEN a result is MATCHED_* THE SYSTEM SHALL display the stored Spanish verbatim with the English source beneath it.
3. WHEN rendering a matched result THE SYSTEM SHALL recompute the Spanish hash. IF it differs from the package THEN THE SYSTEM SHALL render the statement as unmatched.
4. WHEN a result is not MATCHED_* THE SYSTEM SHALL display the English and the exact notice "Sin traducción oficial disponible en esta guía." and no Spanish content.
5. WHEN the user opens Fuente THE SYSTEM SHALL show label file, accepted date, page, English source, guide edition, section, page, entry ID, guide English and Spanish, match type, and engine version.
6. THE SYSTEM SHALL show per-product coverage as "N de M frases…", where M includes unmatched and UNPARSED statements.

### Requirement 11: REI and companion constraints (FR-018, SAFE-013, SAFE-014)
**User Story:** As a safety reviewer, I want the app never to suggest when it is safe to re-enter, so that it cannot contradict posted warning signs.

#### Acceptance Criteria
1. WHEN showing Agricultural Use Requirements statements THE SYSTEM SHALL render them as unmatched, plus the reviewed static line directing users to signs and their employer.
2. THE SYSTEM SHALL NOT compute, store, or display any REI countdown, expiry time, timer, or "safe to enter" state.
3. WHEN generating companion materials THE SYSTEM SHALL label them "Material de apoyo" and SHALL NOT reproduce or modify the prescribed warning-sign design.

### Requirement 12: Offline packages and search (FR-011, 012, 014, NFR-003, GATE-002)
**User Story:** As a handler without signal, I want saved products to open on my phone, so that I can read safety information in the field.

#### Acceptance Criteria
1. WHEN the user saves a product THE SYSTEM SHALL download the package and its audio, verify all hashes, and commit atomically.
2. IF any hash check fails THEN THE SYSTEM SHALL not save, and SHALL report the failure.
3. WHILE the device is offline THE SYSTEM SHALL open saved products and search the cached catalog by number and name.
4. IF a product is not saved and the device is offline THEN THE SYSTEM SHALL say so and SHALL NOT show partial data.
5. THE SYSTEM SHALL request persistent storage on first save and show storage use.

### Requirement 13: Audio (FR-010, DATA-014, SAFE-017, GATE-003)
**User Story:** As a worker who reads with difficulty, I want to hear the Spanish safety statements, so that I understand them.

#### Acceptance Criteria
1. THE SYSTEM SHALL generate or accept audio only for worker-display-eligible Spanish strings, with an `assetId` bound to the exact Spanish hash and source record.
2. THE SYSTEM SHALL show a play control only for statements whose audio asset is APPROVED and hash-verified.
3. IF an audio asset is missing or mismatched THEN THE SYSTEM SHALL hide its play control and leave the text unchanged.

### Requirement 14: Employer companion workflow (FR-015, 016, 017), Phase 5 only
**User Story:** As a crew leader or employer, I want printable bilingual references and a way to preload crew phones, so that workers without signal or smartphones still get information.

#### Acceptance Criteria
1. WHEN printing a reference sheet THE SYSTEM SHALL include identity fields, the label version, statements per Requirement 10, and the companion footer.
2. WHEN generating a QR companion card THE SYSTEM SHALL encode only the product and label file identifiers.
3. WHEN a worker opens a preload link THE SYSTEM SHALL show the product list and total size and ask before downloading.

### Requirement 15: Accessibility and language (FR-019, FR-020, NFR-005, NFR-013, SAFE-018)
**User Story:** As a user in sunlight with gloves, I want large, clear controls in Spanish, so that I can use the app quickly.

#### Acceptance Criteria
1. THE SYSTEM SHALL use touch targets ≥ 56×56 CSS px and text contrast ≥ 4.5:1.
2. THE SYSTEM SHALL mark Spanish and English content with correct `lang` attributes.
3. THE SYSTEM SHALL default the UI to Spanish and offer an English toggle for UI chrome only.
4. WHEN the app starts for the first time THE SYSTEM SHALL show the limitations screen, including that the label is the legal authority.

### Requirement 16: Privacy and security (NFR-007, SAFE-016)
**User Story:** As a worker worried about retaliation, I want the app to collect nothing about me, so that using it carries no risk.

#### Acceptance Criteria
1. THE SYSTEM SHALL not include analytics, accounts, or third-party scripts.
2. THE SYSTEM SHALL not transmit camera images or recognised text off the device.
3. THE SYSTEM SHALL render label text as text nodes only and enforce a restrictive Content Security Policy.
4. WHEN a deep link or QR contains an identifier THE SYSTEM SHALL validate it against the identifier patterns before use.

### Requirement 17: Kiro engineering artifacts (KIRO-001 to 008)
**User Story:** As a judge, I want to see real, varied Kiro usage, so that I can assess the technological implementation.

#### Acceptance Criteria
1. THE SYSTEM SHALL keep `.kiro/specs`, `.kiro/steering`, `.kiro/hooks`, and `.kiro/settings/mcp.json` committed and never git-ignored.
2. WHEN a hook command runs THE SYSTEM SHALL append a JSON line with hook name, UTC timestamp, result (`pass`, `fail`, `skipped`, `blocked`, `error`), exit code, and whether an event payload was received on STDIN, to `docs/kiro-evidence/hook-runs.log`. A check that examined nothing SHALL be logged as `skipped`, never as `pass`.
3. THE SYSTEM SHALL include property-based tests named by property ID and linked to the requirements in `design.md`.
4. THE SYSTEM SHALL provide MCP servers for PPLS lookups and guide search that never return machine-generated Spanish.

### Requirement 18: Non-functional requirements (NFR-001 to NFR-013)
**User Story:** As a product owner, I want measurable quality targets, so that "good enough" is testable and nothing is claimed without a measurement.

All numeric targets are **proposed** until measured (`docs/05`).

#### Acceptance Criteria
1. WHEN a saved product is opened on the reference Android device THE SYSTEM SHALL become interactive within 1.5 s and reach safety content within 3 interactions from the scan result (NFR-001).
2. WHEN OCR runs THE SYSTEM SHALL show candidates within 5 s of capture, with OCR assets cached at ≤ 6 MB (NFR-002).
3. THE SYSTEM SHALL keep the app shell ≤ 400 KB gzip, each package ≤ 300 KB, each product's audio ≤ 3 MB, and the full MVP catalog ≤ 60 MB, and SHALL report these sizes in a build report (NFR-004).
4. THE SYSTEM SHALL meet WCAG 2.2 AA contrast, base text ≥ 18 px, Spanish safety text ≥ 22 px, usability at 200% font scaling, and visible text labels on every icon (NFR-005).
5. THE SYSTEM SHALL run the demo journey with network access to `*.epa.gov` blocked (NFR-006).
6. THE SYSTEM SHALL pass `mypy --strict` on `ev_pipeline.match`, `ev_pipeline.guide` and `ev_pipeline.package`, TypeScript `strict`, and ≥ 90% branch coverage on the matcher and normalizer (NFR-008).
7. THE SYSTEM SHALL build one label in ≤ 60 s on a developer laptop, excluding download (NFR-010).
8. WHEN preparing a release THE SYSTEM SHALL require a PPLS re-check within 30 days and a guide-edition check (NFR-011).
9. THE SYSTEM SHALL support Android Chrome (current and previous major) as primary and iOS Safari 17+ as secondary, with iOS behaviour recorded in the device matrix (NFR-012).
10. WHEN UI chrome copy is added or changed THE SYSTEM SHALL record a native Spanish speaker review with reviewer role and date in `docs/reviews/spanish-ui.md` (NFR-013).

### Requirement 19: Safety invariants (SAFE-001 to SAFE-019; steering I1–I12)
**User Story:** As a handler who may act on what the app shows, I want hard guarantees about what Spanish appears and what never does, so that the app cannot cause a harmful action through a wrong translation.

#### Acceptance Criteria
1. THE SYSTEM SHALL NOT use any LLM, machine translation, or translation API to produce, complete, or modify Spanish safety text (I1, SAFE-001).
2. THE SYSTEM SHALL display Spanish safety text only through one of the four eligible approved statuses defined by ADR-002: `VERIFIED_OFFICIAL_LABEL`, `VERIFIED_GUIDE_EXACT`, `VERIFIED_GUIDE_TEMPLATE`, or `HUMAN_REVIEWED`. Each status SHALL satisfy its distinct provenance and human-gate requirements; Guide statuses additionally require G1 PASS for worker publication (I2, SAFE-001).
3. THE SYSTEM SHALL preserve and show the original English statement with any Spanish (I3, SAFE-002).
4. IF the count of any negation token differs between a statement and the matched entry after slot filling THEN THE SYSTEM SHALL reject the match (I4, SAFE-006).
5. IF numbers, units, PPE items, PPE header association, or exposure-route association differ THEN THE SYSTEM SHALL reject the match (I5, SAFE-007, 008, 009).
6. IF two or more candidate entries have different Spanish THEN THE SYSTEM SHALL reject the match (I6, SAFE-011).
7. WHEN a product, alias, or label version is uncertain THE SYSTEM SHALL require explicit user confirmation and SHALL NOT preselect when there are two or more candidates (I7, SAFE-004, 005).
8. WHEN a statement is not matched THE SYSTEM SHALL show the English and the exact notice, and SHALL show UNPARSED regions with their page (I8, SAFE-003).
9. THE SYSTEM SHALL NOT state or imply that the app, its content, or any translation is official, EPA-approved, compliant, certified, or validated by users (I9, SAFE-018, 019).
10. THE SYSTEM SHALL NOT implement REI or re-entry countdowns, timers, expiry times, "safe to enter" states, or re-entry notifications until GATE-004 is independently verified (I10, SAFE-013).
11. WHEN a result is MATCHED_* THE SYSTEM SHALL attach a complete audit record, and SHALL NOT place statements from more than one label file in a package (I11, I12, SAFE-005, 012).
12. IF a critical error appears in the regression corpus, the G1 audit, or package validation THEN THE SYSTEM SHALL block release (SAFE-019).

### Requirement 20: Gates and claims discipline (GATE-001 to GATE-004)
**User Story:** As a product owner, I want public claims limited to what evidence supports, so that the project is honest with users, judges, and itself.

#### Acceptance Criteria
1. WHILE GATE-002 is not PASS with device evidence THE SYSTEM SHALL NOT use "works offline" or "funciona sin señal" in UI, docs, or video, and SHALL use "diseñada para funcionar sin señal (en pruebas)".
2. WHILE GATE-003 is not PASS THE SYSTEM SHALL NOT claim audio is reviewed, and SHALL ship only APPROVED audio assets.
3. WHILE no user organisation has validated the product THE SYSTEM SHALL NOT claim user validation.
4. THE SYSTEM SHALL state in the UI and docs that the label is the legal authority and that the app does not replace the label, the WPS central posting, or the prescribed warning sign.
5. WHEN the status of any gate changes THE SYSTEM SHALL record it with evidence in `docs/20-open-decisions-and-risks.md` and the README gate table, and SHALL NOT change a gate threshold without a recorded human decision (DEC-001).

### Requirement 21: Automation boundaries (human-only actions)
**User Story:** As a safety reviewer, I want human judgements to stay human, so that automation cannot self-certify safety-critical data.

#### Acceptance Criteria
1. THE SYSTEM SHALL NOT allow an automated agent to set a guide entry or template to VERIFIED, write gold annotations or audit verdicts, record a G1 PASS, approve audio, or close a DEC entry.
2. WHEN a task is marked [HUMAN] THE SYSTEM SHALL leave it unchecked until a person records completion with evidence.
3. IF a guide entry is marked VERIFIED without `verifiedBy` and `verifiedAt` THEN THE SYSTEM SHALL fail the provenance check.
4. IF a recorded G1 decision is inconsistent with the decision rule in `docs/16` §8 THEN THE SYSTEM SHALL fail the results-integrity check.
5. WHILE the G1 decision is not PASS THE SYSTEM SHALL block Guide-derived worker publication and Guide matching release claims through the capability-aware gate hook and package validator, while allowing independent capabilities listed in ADR-001.

### Requirement 22: Source-specific Spanish resolution (ADR-002)
**User Story:** As a worker, I want every Spanish statement to identify why it is eligible, so that I can distinguish an official product document, the EPA Guide and an independently reviewed human translation.

#### Acceptance Criteria
1. WHEN resolving a statement THE SYSTEM SHALL keep official-label, Guide exact, Guide template and human-reviewed candidates in distinct typed records, and SHALL NOT collapse them into a generic verified boolean.
2. WHEN an official product-specific Spanish candidate is proposed THE SYSTEM SHALL require exact product and version identity, preserved source document URL and SHA-256, original document access, extraction state, English and Spanish spans, and a human association confirmation before returning `VERIFIED_OFFICIAL_LABEL`.
3. WHEN a Guide candidate is proposed THE SYSTEM SHALL require a human-VERIFIED entry/template and all deterministic guards; while G1 is not PASS it SHALL remain non-displayable to workers.
4. WHEN a human translation is submitted THE SYSTEM SHALL remain `PENDING_REVIEW` until a different authorized reviewer approves it; a disagreement requiring adjudication SHALL remain non-displayable until a separate authorized adjudication is recorded.
5. IF product identity, label version, source hash, English source, Spanish source, approval authority, negation, numbers, units, PPE, route or provenance is missing or inconsistent THEN THE SYSTEM SHALL return `AMBIGUOUS`, `REJECTED`, `STALE_VERSION` or `UNAVAILABLE` with no worker-facing Spanish.
6. THE SYSTEM SHALL report per-source counts separately and SHALL NOT combine Guide, official-label and human-reviewed content into one coverage percentage or the G1 metric.
7. GIVEN identical source documents, corpus and approved review records, THE SYSTEM SHALL produce byte-identical resolution decisions and package hashes.

## Traceability matrix

| Req | Register IDs | Design components | Tasks | Primary tests |
|---|---|---|---|---|
| 1 G1 gate | GATE-001, FR-* in `docs/16` | `benchmark/g1`, `ev_pipeline.cli` | 0.3, 0.9, 0.10, 0.11, 0.12 | benchmark metric tests; manifest test |
| 2 EPA data | DATA-001/002/003/007/008/015 | `ppls`, `labels`, `snapshot` | 0.2, 1.2, 1.3, 1.4 | IT-PPLS-01/02, IT-LABEL-01 |
| 3 Aliases and identity | DATA-004, SAFE-004 | `ppls` alias map, `CatalogService` | 1.1, 3.3, 3.4 | UT-ALIAS-01/02, IT-ALIAS-01 |
| 4 Guide corpus | DATA-005/006 | `guide` | 0.4.1–0.4.4 | IT-GUIDE-01; quote-pairing unit tests |
| 5 PDF and segmentation | DATA-009/010/011 | `pdf`, `segment` | 0.6, 0.7 | PBT-SEG-01; hard-case fixtures |
| 6 Matching | DATA-012, SAFE-001/006–011 | `match` | 0.5, 0.8, 2.1 | PBT-NORM-01..03, PBT-MATCH-01..05, PBT-TPL-01/02 |
| 7 Audit and packages | DATA-013, SAFE-005/012/016 | `package` | 2.2, 2.4 | UT-PKG-01, PBT-PKG-01/02, PBT-SER-01, REG-DET-01 |
| 8 RegNo and OCR | FR-001/002/003 | `RegNoService`, `OcrService` | 3.2, 3.9 | UT-REG-01..06, PBT-REG-01, UT-OCR-01..04 |
| 9 Version and freshness | FR-004/005/021, SAFE-015 | product screen | 3.4, 4.3 | E2E-05 |
| 10 Display and source | FR-006..009/013, SAFE-002/003 | `StatementCard`, `RenderGuard`, source screen | 3.5, 3.6 | UT-RENDER-01/02, PBT-RENDER-01, E2E-08/09 |
| 11 REI and companion | FR-018, SAFE-013/014 | validators, AG_USE rendering | 2.2, 3.7, 5.1, 5.2 | UT-REI-01, PBT-REI-01 |
| 12 Offline and search | FR-011/012/014, NFR-003, GATE-002 | `PackageStore`, service worker | 4.1–4.4 | OFF-01..08, FI-01, FI-03 |
| 13 Audio | FR-010, DATA-014, SAFE-017, GATE-003 | `audio`, `AudioService` | 4.5, 4.6 | AUD-01..04 |
| 14 Employer workflow | FR-015/016/017 | print sheet, QR card, preload | 5.1–5.3 | E2E-15 |
| 15 Accessibility and language | FR-019/020, NFR-005/013, SAFE-018 | UI shell | 3.1, 3.8, 4.7 | A11Y-01..06 |
| 16 Privacy and security | NFR-007, SAFE-016 | CSP, deep-link validation | 3.1, 3.10, 5.2, 5.3 | E2E-NET, CSP test |
| 17 Kiro artifacts | KIRO-001..008 | `.kiro/`, `scripts/kiro_hook.py`, MCP | 0.0, 0.1.5, 0.1.6, 6.1–6.4 | `test_kiro_hook.py` |
| 18 NFRs | NFR-001..013 | all | 3.1, 3.10, 4.1, 4.4, 4.7, 6.5 | size report, axe-core, device matrix |
| 19 Safety invariants | SAFE-001..019, I1–I12 | `match`, `package`, `RenderGuard`, hooks | 0.8, 2.2, 3.5, 3.7 | PBT-MATCH-*, PBT-REI-01, Spanish literal guard |
| 20 Gates and claims | GATE-001..004 | docs, README, UI copy | 0.12, 4.4, 4.6, 6.8 | copy review; `docs/20` check |
| 21 Automation boundaries | KIRO-003, DATA-006 | hooks, steering, agents | 0.1.5, 0.1.6, 0.4.3, 0.9, 0.11 | provenance and results-integrity hook tests |
| 22 Source-specific resolution | SAFE-001/002/004–012, ADR-002 | `translate`, review service, package validator, `RenderGuard` | P1.1–P4.6 | source-resolution, approval-state, stale-version and package-negative tests |
