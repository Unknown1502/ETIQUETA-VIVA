# Requirements Document

## Introduction

Etiqueta Viva shows the safety sections of official EPA pesticide labels in Spanish. It shows Spanish **only** where the EPA Spanish Translation Guide for Pesticide Labeling (STGPL, 2nd ed., Dec 2024) provides the exact wording. The app is offline-capable, has audio, and every sentence is auditable.

This spec was drafted outside Kiro (Design-First import, see `docs/17-kiro-engineering-strategy.md` §0). Each requirement references the canonical register in `docs/02-product-requirements-document.md` (FR-, DATA-, SAFE-, NFR-, GATE-, KIRO- IDs). Evidence IDs (E*, T*, V*) refer to `docs/01-evidence-and-traceability.md`.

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
7. WHILE the G1 decision is not PASS THE SYSTEM SHALL block execution of Phase 1–6 tasks (enforced by the PreTaskExec gate hook once created).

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
5. IF any `esText` in a package is not a VERIFIED entry string or a verified template instantiation THEN THE SYSTEM SHALL fail the build.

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
1. THE SYSTEM SHALL generate audio only for VERIFIED guide Spanish strings, with an `assetId` derived from entry ID and Spanish hash.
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
2. WHEN a hook runs THE SYSTEM SHALL append its name, timestamp, and exit code to `docs/kiro-evidence/hook-runs.log`.
3. THE SYSTEM SHALL include property-based tests named by property ID and linked to the requirements in `design.md`.
4. THE SYSTEM SHALL provide MCP servers for PPLS lookups and guide search that never return machine-generated Spanish.
