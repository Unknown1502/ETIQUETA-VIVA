# Design Document

## Overview
- **Build/publish pipeline:** deterministic Python turns validated EPA product responses and exact source PDFs into source-provenanced, one-label packages. `ev_pipeline.match` remains the pure Guide matcher. `ev_pipeline.translate` resolves three independent Spanish pathways under ADR-002.
- **Internal review service:** FastAPI + SQLite handles authentication, translator/reviewer separation, official-label association confirmation, Guide verification records, immutable audit and static publication. It is not a worker dependency.
- **Worker runtime:** a static, offline-first Preact PWA reads validated published packages and documents. It never calls EPA or the review service and has no runtime LLM.
- **Gates:** ADR-001 replaces the global phase gate. G1 remains INCOMPLETE and blocks Guide-derived worker publication/claims, but not independent infrastructure or the separately governed sources.

Detailed documents:
- `docs/07-system-architecture.md`, `docs/08-data-sources-and-ingestion.md`
- `docs/09-pdf-parsing-and-segmentation.md`, `docs/10-spanish-matching-engine.md`
- `docs/11-domain-data-models.md`, `docs/12-api-contracts.md`
- `docs/13-offline-pwa-and-audio.md`, `docs/14-safety-security-and-privacy.md`

## Architecture
```mermaid
flowchart LR
  subgraph Build["Build time (Python 3.11)"]
    A[ppls client] --> B[(snapshot)]
    C[label downloader] --> B
    D[guide ingester + human verification] --> E[(guide corpus)]
    B --> F[pdf extractor] --> G[segmenter] --> H[source resolver]
    D[Guide ingestion + human verification] --> E[(Guide corpus)] --> H
    Q[official product/version Spanish source] --> H
    R[human translation + independent review] --> H
    H --> I[validators + capability gates] --> J[(packages + catalog + source docs)]
    E --> K[audio eligibility + human review] --> L[(approved audio)]
    H --> M[G1 benchmark: Guide path only]
    S[internal review service] --> R
    S --> Q
    S --> J
  end
  J --> N[static hosting]
  L --> N
  N --> O[PWA: Preact + Workbox + IndexedDB + tesseract.js]
```
Decision record: Option A (static catalog) was selected over an online processing service and over an in-browser engine (`docs/07` §1; DEC-010).

## Components and Interfaces
| Component | Interface (summary) | Requirements |
|---|---|---|
| `ev_pipeline.ppls` | `fetch_product(regno) -> RawProductResponse`; `validate(raw) -> list[ProductRecord]`; `alias_map(records) -> dict[str, list[str]]` | 2, 3 |
| `ev_pipeline.labels` | `download(product_raw, pdffile) -> SourcePdf` (raises if `pdffile` not in raw) | 2 |
| `ev_pipeline.guide` | `ingest(pdf) -> list[GuideEntry]`; `verify(entry_id, status, role)`; `build_index(entries) -> GuideIndex` (VERIFIED only) | 4 |
| `ev_pipeline.pdf` | `extract(pdf) -> list[PageWords]`; `classify_pages(...)` | 5 |
| `ev_pipeline.segment` | `segment(pages) -> list[LabelSection], list[EnglishStatement]` | 5 |
| `ev_pipeline.match` | Pure Guide key/guard engine; `match_section(...)` never sees other source types | 4, 6 |
| `ev_pipeline.translate` | typed source records, Guide adapter, official product/version source adapter, human-review state machine, deterministic resolver and worker publish gate | 19, 22 |
| `ev_service` | internal authentication, assignments, review/adjudication, append-only audit and static publication; never called by worker devices | 16, 21, 22 |
| `ev_pipeline.package` | one-label build and source-specific validation; blocks Guide statuses unless G1 PASS | 7, 22 |
| `benchmark/g1` | `run(corpus, gold) -> CoverageEvaluation` | 1 |
| `app` services | `RegNoService`, `OcrService`, `CatalogService`, `PackageStore`, `RenderGuard`, `AudioService` (`docs/12` §4) | 8–16 |
| `mcp/ev_mcp` | `ppls_get_product`, `ppls_list_label_versions`, `guide_search`, `guide_get_entry`, `match_dry_run` | 17 |

### Matching algorithm (summary of `docs/10` §5)
1. Span exact (longest first, non-overlapping, ties → ambiguous).
2. Single exact.
3. Verified templates (exactly one).
4. Partial diagnostics.

Guards: G-VER, G-AMB, G-NEG, G-NUM, G-UNIT, G-ROUTE, G-PPE, G-SLOT, G-SCOPE. **Fail closed.**

### Sequence: device opens a saved product
```mermaid
sequenceDiagram
  participant U as User
  participant UI as PWA UI
  participant C as CatalogService
  participant S as PackageStore
  participant R as RenderGuard
  U->>UI: confirm Reg. No. 352-384
  UI->>C: resolve("352-384")
  C-->>UI: product 61842-55 (PREVIOUS_TRANSFER)
  UI->>U: transfer banner + version list
  U->>UI: confirm version 061842-00055-20250729
  UI->>S: get(61842-55, 061842-00055-20250729)
  S-->>UI: package (hash verified)
  loop each statement
    UI->>R: verify(result, pkg)
    R-->>UI: OK | DOWNGRADE_TO_UNMATCHED
  end
  UI->>U: sections, cards, coverage, label date
```

## Source-resolution design (ADR-001, ADR-002)

The central resolver is pure over immutable inputs. It accepts exact product/label identity, one English statement with page/span, a human-VERIFIED Guide corpus, official product/version source records and persisted human-review records. It emits one typed decision with `status`, `displayEligible`, `source`, `provenance`, `reason` and input hashes.

Eligibility order is not a trust ranking that silently chooses one source. If eligible sources overlap and carry different Spanish, the resolver returns `AMBIGUOUS`. Agreement can collapse only when the Spanish is byte-identical and each source independently passes its own gate. Unknown statuses and missing evidence fail closed.

Guide results use `VERIFIED_GUIDE_EXACT` / `VERIFIED_GUIDE_TEMPLATE` and are worker-eligible only when both the entry/template verification and G1 release gate pass. Official product sources use `VERIFIED_OFFICIAL_LABEL` and require exact product/version/document identity plus human-confirmed span association. Human records use `HUMAN_REVIEWED` only after translator/reviewer separation and any required adjudication. Other states never carry worker-facing Spanish.

Coverage output is a map of separate source/status counts. No combined percentage is produced, and only Guide results enter G1.

## Data Models
Versioned JSON Schemas in `schemas/*.v1.json` per `docs/11-domain-data-models.md`: Product, RegistrationNumber, LabelVersion, SourcePdf, LabelSection, EnglishStatement, GuideEntry, TemplateMatch, MatchResult, SafetyWarning, AuditRecord, OfflinePackage (`product-package.v1`), CatalogIndex, AudioAsset, CoverageEvaluation.

## Error Handling
| Condition | Handling |
|---|---|
| PPLS timeout/5xx/429 | retry ×3 with backoff; then FETCH_FAILED in the run report; exit 3 if requested product |
| Schema drift | SCHEMA_DRIFT_ERROR; exit 4 |
| PDF parse failure/timeout | PARSE_FAILED; no package; exit 5 |
| Any SAFE validator breach | no package; exit 6 |
| G1 NO_GO | exit 7; Phases 1–6 blocked |
| Device hash mismatch | refuse display (SAFE-016) |
| Device render hash mismatch | downgrade to unmatched (SAFE-001) |
| Quota exceeded | refuse save with sizes |

## Subsystem Design

### EPA integration (`ppls`, `labels`, `snapshot`) — Requirements 2, 3
- One `EpaSession` wraps `httpx`: ≤ 1 request/s, connect 10 s, read 60 s (JSON) or 180 s (PDF), 3 retries at 2/4/8 s on 429, 5xx and timeouts, no retry on 404, descriptive User-Agent without personal data.
- `validate_response` enforces DATA-001: `items` is an array, `eparegno` and `pdffile` match their patterns, `pdffile_accepted_date` parses as `%B %d, %Y`. Missing required fields raise `SchemaDriftError` (exit 4). Unknown fields are logged as `SCHEMA_DRIFT_INFO`.
- `label_url()` builds a URL only from a validated `pdffile` and refuses anything else.
- A download is accepted only with a PDF content type, ≤ 50 MB, and a body starting `%PDF`. SHA-256, bytes, fetch time, status are stored. Snapshots are immutable; a re-fetch creates a new dataset version.
- Identity fields stay separate (`queryRegNo`, `productId`, `labelFileId`, `labelRegNo`, `acceptedDate`). The alias map is multi-valued on collision.

### PDF processing (`pdf`, `segment`) — Requirement 5
Stages: page classification (LETTER / LABEL / OTHER) → word extraction with bbox → column and reading-order reconstruction → lines with de-hyphenation → section detection (guide-covered sections, repeated instances kept) → blocks (paragraph, list, first-aid table) → statements plus `UNPARSED`.
- Extraction runs in a subprocess with a 120 s timeout. No text layer marks the label `NO_TEXT_LAYER`.
- Observed on real G1 labels (2026-12 exploration, not yet a result): some labels are landscape booklets with two columns whose default `pdfplumber` extraction merges words without spaces. The segmenter must set a smaller `x_tolerance` (1.5 worked on a sample page) and treat bullet glyphs rendered as `(cid:121)` or `(cid:120)` as list markers. Both need fixtures from the real corpus.
- Statements keep `page`, `bbox`, `sectionId`, `sectionInstance`, `blockType`, `listHeaderId?`, `route?`, `rawText`, `offsetMap`, `confidence`. Nothing is dropped.

### Deterministic Spanish matching (`match`, `guide`) — Requirements 4, 6
- Guide ingestion reads STGPL tables with `pdfplumber`, anchoring columns on the header words (`When to Use`, `English`, `Spanish`). Cell text is assigned by x-position, because some tables (6.8) have nested sub-tables that `find_tables()` mis-splits. Quoted strings are phrase units, paired by position. Count mismatch → `NEEDS_MANUAL`.
- Every entry starts `NEEDS_MANUAL`. Only a human sets `VERIFIED`. Only VERIFIED entries enter the index. Duplicate keys with different Spanish become `AMBIGUOUS_IN_GUIDE`.
- Matching order: span exact, single exact, verified templates (inactive until `templateVerified`), partial diagnostics. All guards must pass; any failure is a typed `UNMATCHED_*` status. The module is pure.
- Forbidden: fuzzy thresholds, substring acceptance, any generation or editing of Spanish.

### Provenance and audit — Requirements 7, 22
- Every displayed source carries the exact label file/hash, page/span and English text. Guide records add Guide edition/hash/section/page/entry and engine/corpus versions. Official product records add exact official document URL/ID/date/hash, Spanish page/span, extraction state and human association confirmation. Human records add assignment, submission, independent review, disagreement/adjudication where required, approval and immutable audit hashes.
- Packages are portable canonical JSON. A validator fails the build on mixed label files, Spanish under ineligible states, Guide output while G1 is not PASS, wrong/stale official source identity, unauthorized human approval, missing provenance or Spanish/text hash differences.
- The device recomputes package and statement hashes through `PackageStore` + `RenderGuard`. Any mismatch renders English plus the unavailable indicator and never creates a Spanish content node.

### Offline PWA — Requirements 8–12, 15, 16
- Static Vite/Preact/strict-TypeScript app, hash router, Workbox service worker, `idb` PackageStore, JSON UI localization and typed package schemas. The shell is precached; packages and exact source PDFs are downloaded explicitly, hash-verified and committed in one IndexedDB transaction.
- Every package read goes through PackageStore integrity verification and RenderGuard source/status verification. Offline search uses only the saved catalog. The device never contacts EPA or the internal review service.
- Camera frames remain on device. OCR results are untrusted suggestions and always go to identity confirmation.
- Browser emulation is integration evidence only. GATE-002 still requires real-device airplane-mode restart evidence; copy remains testing-language until then.

### Audio — Requirement 13
- One asset per distinct verified Spanish string, with `assetId = sha256(entryId + "\n" + esSha256)[:16]`. The engine is undecided (DEC-003). The English source is never voiced.
- Every asset needs a native-speaker APPROVED review (GATE-003). The player appears only for an APPROVED, hash-verified asset. Otherwise the control is hidden and the text is unchanged.

### Employer workflow — Requirement 14 (Phase 5, after Phase 4)
- Printable bilingual sheet built from the same packages, with identity fields, label version, and the footer "Material de apoyo".
- QR companion card encodes only `productId` and `labelFileId`, validated against the ID patterns on open. It is separate from, and never styled as, the federally prescribed warning sign.
- Preload link lists products and total size and asks before downloading. No REI logic anywhere.

### Security and failure handling — Requirements 16, 19
- Trust boundaries TB-1..TB-6 (EPA JSON, label PDFs, guide parsing, static host to device, camera/OCR, deep links). Text renders as text nodes only; CSP `default-src 'self'`, with a `wasm-unsafe-eval` allowance to be verified for tesseract.js.
- Every guard failure, hash mismatch, or uncertainty resolves to unmatched. Exit codes follow `docs/12` §2.

## Enforcement Layer (Kiro configuration) — Requirements 17, 19, 21
How the safety rules are enforced in this workspace, and what is **not** enforced.

| Mechanism | File(s) | Enforces | Limit |
|---|---|---|---|
| Always-on steering | `.kiro/steering/safety-and-content-rules.md`, `product-context.md`, `architecture.md`, `implementation-workflow.md` | Invariants I1–I12, human-only actions, gate check before tasks | Guidance to the model, not a technical barrier |
| File-matched steering | `coding-and-testing-standards.md`, `data-provenance.md` | Coding, test, and provenance rules when matching files are in play | Loads only for matching files |
| Hooks (command) | `.kiro/hooks/*.json` calling `scripts/kiro_hook.py` | Tests on save, negation tests, guide provenance, Spanish literal guard, G1 results integrity, task gate, task completion checks, stop-time scan | `PostFileSave` fires only for agent edits, not manual ones. The scans are heuristic: a clean result means "no match for these patterns". |
| Custom agents | `.kiro/agents/*.md` | Role scope through `permissions.rules` (write allow and deny paths) and role-specific rules | Workspace must be trusted. Rule behaviour should be exercised before relying on it. |
| Tests | `pipeline/tests/test_kiro_hook.py` | The checks and the hook matchers behave as specified | Tests the scripts, not Kiro's firing of hooks |

Known unknowns, recorded rather than guessed: the STDIN payload of `PreTaskExec` is undocumented, so the gate hook captures it on first run and does not enforce when it finds no task number. Whether non-zero exits other than 2 block `PreToolUse` is documented inconsistently, so no hook depends on it. Project agents inherit steering inconsistently across docs, so each agent lists steering explicitly.

## Testing Strategy
Defined in `docs/15-testing-and-verification.md`:
- unit (UT-*);
- property (PBT-*);
- integration (IT-*);
- E2E (E2E-*) with EPA blocked;
- regression corpus (REG-CORPUS, REG-DET-01);
- offline on devices (OFF-*);
- audio (AUD-*);
- accessibility (A11Y-*);
- failure injection (FI-*).

Hooks run engine tests on save and G1 regression after tasks (`docs/17` §4).

## Correctness Properties
Properties are implemented with Hypothesis (pipeline) and fast-check (app). Each is named by its ID.

**Property P1 (normalization idempotence):** *For any* string s, `key(key(s)) == key(s)`. **Validates: Requirements 6.9, 7.4** (PBT-NORM-01)

**Property P2 (digit preservation):** *For any* string s, the sequence of digits in `key(s)` equals that in `NFKC(s)`. **Validates: Requirements 6.5** (PBT-NORM-02)

**Property P3 (negation preservation in normalization):** *For any* string s, the multiset of negation tokens in `key(s)` equals that in `casefold(NFKC(s))`. **Validates: Requirements 6.5** (PBT-NORM-03)

**Property P4 (provenance):** *For any* statement and verified corpus, every MATCHED_* result's `esText` is a VERIFIED entry Spanish string or a verified template instantiation. **Validates: Requirements 4.3, 6.1, 7.5** (PBT-MATCH-01)

**Property P5 (negation mutation):** *For any* guide English e and any mutation that adds or removes a negation token, the mutated statement never matches e's Spanish. **Validates: Requirements 6.5** (PBT-MATCH-02)

**Property P6 (number mutation):** *For any* matched statement, changing any digit yields no match to the same entry. **Validates: Requirements 6.5** (PBT-MATCH-03)

**Property P7 (determinism):** *For any* inputs, matching results are identical across runs and across permutations of guide load order. **Validates: Requirements 6.9, 7.4** (PBT-MATCH-04)

**Property P8 (no substring acceptance):** *For any* entry English e and any non-empty clause c, the statement `e + " " + c` is never MATCHED. **Validates: Requirements 6.4** (PBT-MATCH-05)

**Property P9 (template slot safety):** *For any* slot value containing a negation token, a sentence terminator, or more than 6 tokens, template matching is rejected. **Validates: Requirements 6.3, 6.5** (PBT-TPL-01)

**Property P10 (single label file per package):** *For any* assembled package, all statements share one `labelFileId`. **Validates: Requirements 7.2** (PBT-PKG-02)

**Property P11 (canonical serialisation):** *For any* package p, `parse(canonical(p)) == p`, and canonical bytes are stable. **Validates: Requirements 7.3, 7.4** (PBT-SER-01)

**Property P12 (no REI timing; unmatched rendering):** *For any* package, no Agricultural Use statement carries Spanish and no time-valued expiry field exists. *For any* non-MATCHED result, the rendered card contains the exact notice and no Spanish content node. **Validates: Requirements 10.4, 11.1, 11.2** (PBT-REI-01, PBT-RENDER-01)

**Property P13 (segmentation completeness):** *For any* synthetic label section, the concatenation of statement and UNPARSED raw texts equals the section text modulo recorded offset operations. **Validates: Requirements 5.5** (PBT-SEG-01)

## Security Boundaries
- TB-1 EPA JSON (schema validation).
- TB-2 label PDFs (subprocess, timeout, size cap).
- TB-3 guide parsing (human verification).
- TB-4 static host → device (hash verification).
- TB-5 camera/OCR (mandatory confirmation).
- TB-6 deep links (ID regex).

Details in `docs/07` §5 and `docs/14` §3.
