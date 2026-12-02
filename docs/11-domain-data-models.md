# 11 — Domain Data Models

Related: [10](10-spanish-matching-engine.md) · [12](12-api-contracts.md) · [13](13-offline-pwa-and-audio.md)

## Conventions
- JSON Schema draft 2020-12, stored in `schemas/` as `<model>.v<major>.json`. Python models are generated or hand-mirrored (pydantic v2); TypeScript types are generated with `json-schema-to-typescript`.
- Every document has `"schemaVersion": "MAJOR.MINOR.PATCH"`. **MAJOR** = breaking (app must refuse unknown majors); **MINOR** = additive optional fields; **PATCH** = docs only.
- Canonical JSON for hashing: UTF-8, sorted keys, no insignificant whitespace, `\n` line ending, integers only in identity fields (NFR-009).
- IDs are strings; dates are ISO-8601 (`YYYY-MM-DD` or `…Z`).

## Entity relationships
```mermaid
erDiagram
  PRODUCT ||--o{ REG_ALIAS : "known as"
  PRODUCT ||--o{ LABEL_VERSION : has
  LABEL_VERSION ||--|| SOURCE_PDF : "stored as"
  LABEL_VERSION ||--o{ LABEL_SECTION : contains
  LABEL_SECTION ||--o{ ENGLISH_STATEMENT : contains
  ENGLISH_STATEMENT ||--o| MATCH_RESULT : "evaluated by"
  MATCH_RESULT }o--o{ GUIDE_ENTRY : references
  MATCH_RESULT ||--o| TEMPLATE_MATCH : "may have"
  MATCH_RESULT ||--|| AUDIT_RECORD : "has (if matched)"
  GUIDE_ENTRY ||--o| AUDIO_ASSET : voiced
  OFFLINE_PACKAGE ||--|| LABEL_VERSION : packages
  COVERAGE_EVALUATION }o--o{ LABEL_VERSION : measures
```

## Models (required = R, optional = O)

### Product (`product.v1`)
| Field | R/O | Type / validation |
|---|---|---|
| productId | R | current `eparegno`, `^\d{1,6}-\d{1,5}(-\d{1,6})?$` |
| productName | R | string, verbatim from PPLS |
| companyName | R | string |
| status | R | enum `Active`, `Inactive`, `Other` (raw value kept) |
| statusDate | O | date |
| signalWordRegistry | O | string (PPLS `signal_word`) |
| rup | R | boolean |
| activeIngredients | R | array of `{name, casNumber?, percent?, pcCode?}` |
| aliases | R | array of RegistrationNumber (incl. self) |
| transfers | R | array of `{previousRegNo, previousCompany, transferredDate}` |
| pplsRawSha256 | R | hex64 |
| pplsCheckedAt | R | datetime |

### RegistrationNumber (`regno.v1`)
| Field | R/O | Notes |
|---|---|---|
| value | R | normalized `C-P` or `C-P-D` |
| kind | R | `CURRENT`, `PREVIOUS_TRANSFER`, `LABEL_FILE`, `DISTRIBUTOR` |
| productId | R | target |

### LabelVersion (`label-version.v1`)
| Field | R/O | Notes |
|---|---|---|
| labelFileId | R | `^\d{6}-\d{5}-\d{8}$` |
| productId | R | |
| labelRegNo | R | `pdffiles[].epa_reg_num` |
| acceptedDate | R | date |
| sourcePdf | R | SourcePdf |
| pageClasses | R | array of `LETTER`/`LABEL`/`OTHER` per page |
| textLayer | R | boolean (false → excluded, [09 §10](09-pdf-parsing-and-segmentation.md)) |

### SourcePdf (`source-pdf.v1`)
`{pdffile R, url R (built only from pdffile per DATA-002), sha256 R, bytes R, fetchedAt R, httpStatus R}`

### LabelSection (`label-section.v1`)
`{sectionId R enum (SIGNAL…AG_USE), instance R int≥1, pageStart R, pageEnd R, headerText R, statementIds R array}`

### EnglishStatement (`statement.v1`)
| Field | R/O | Notes |
|---|---|---|
| statementId | R | `{labelFileId}:p{page}:s{seq}` |
| kind | R | `STATEMENT`, `HEADER`, `UNPARSED` |
| sectionId, sectionInstance | R | |
| page | R | int ≥ 1 |
| bbox | O | `[x0,top,x1,bottom]` in PDF points |
| rawText | R | verbatim (whitespace-collapsed) |
| matchKey | R | per [10 §3](10-spanish-matching-engine.md) |
| blockType | R | `PARAGRAPH`, `LIST_ITEM`, `TABLE_CELL` |
| listHeaderId | O | statementId |
| route | O | enum `SWALLOWED`, `SKIN`, `INHALED`, `EYES` |
| confidence | R | `HIGH`, `MEDIUM`, `LOW` |
| offsetMap | O | array of edit ops (strips, joins) |

### GuideEntry (`guide-entry.v1`)
See the example in [10 §6](10-spanish-matching-engine.md). Fields: `entryId, edition, section, page, en, es, whenToUse?, isTemplate, slots?, enSha256, esSha256, verification{status, verifiedBy, verifiedAt, checks{visual, numerals, negation}}`.

### TemplateMatch (`template-match.v1`)
`{templateId R, slots R array of {name, type (CHOICE|NUMBER_UNIT|NAME_VERBATIM), enValue, esValue}, instantiationRuleId R, ruleVerified R true}`

### MatchResult (`match-result.v1`)
`{statementIds R (≥1; >1 only for MATCHED_EXACT_SPAN), status R enum, esText O (present iff MATCHED_*), esSha256 O, entryRefs O, template O TemplateMatch, guards R map guardId→pass|fail|n/a, reason O string, audit O AuditRecord (present iff MATCHED_*)}`

### SafetyWarning (`safety-warning.v1`)
A device- or build-time notice: `{code R enum (STALE_PACKAGE, TRANSFERRED_REGNO, INACTIVE_PRODUCT, OUT_OF_SCOPE_SECTION, UNPARSED_REGION, INTEGRITY_FAILURE), severity R (info|warn|block), messageKey R, data O}`. Message strings live in the app i18n file, not in packages.

### AuditRecord (`audit-record.v1`)
`{labelFileId, labelSha256, page, bbox?, sourceText, guide{edition, section, page, entryId}, template?, engine{name, version, corpusVersion}}`, all required except bbox/template.

### OfflinePackage (`product-package.v1`)
| Field | R/O |
|---|---|
| schemaVersion, packageId (`{productId}/{labelFileId}`), datasetVersion, builtAt, pplsCheckedAt | R |
| product (Product), labelVersion (LabelVersion) | R |
| sections (LabelSection[]), statements (EnglishStatement[]), results (MatchResult[]) | R |
| coverage `{eligible, matched, unmatchedByStatus{…}, unparsed}` | R |
| audio `[{entryId, assetId, sha256, bytes, url}]` | O |
| warnings (SafetyWarning[]) | R (may be empty) |
| integrity `{algo:"sha256", canonicalSha256}`: hash of the canonical JSON with `integrity` removed | R |

### CatalogIndex (`catalog.v1`)
`{schemaVersion, datasetVersion, builtAt, products:[{productId, productName, altNames[], aliases[], status, signalWordRegistry, versions:[{labelFileId, labelRegNo, acceptedDate, packageUrl, packageSha256, bytes, coverage:{eligible,matched}}]}]}`

### AudioAsset (`audio-asset.v1`)
`{assetId R = sha256(entryId + "\n" + esSha256)[:16], entryId R, esSha256 R, format R ("audio/mpeg"), sampleRateHz R, bitrateKbps R, durationMs R, sha256 R, engine R {name, voice, version}, reviewed R {status: PENDING|APPROVED|REJECTED, reviewerRole?, date?}}`. The app plays only `APPROVED` assets (GATE-003).

### CoverageEvaluation (`coverage-eval.v1`) — G1 output
See [16 §7](16-coverage-gate-protocol.md). Fields: `runId, datasetVersion, corpusManifestSha256, engineVersion, metrics{extractionRecall, coverage, precision, criticalErrors, negationErrors, templateErrors}, perLabel[], perSection[], ci95?{coverageLow, coverageHigh, method}, decision (PASS|NO_GO|INCOMPLETE)`.
