# Design Document

## Overview
- **Build time:** a deterministic Python pipeline turns EPA PPLS product records and stamped label PDFs into per-label-file **packages**. Each package holds the label's safety statements, matched only against a human-verified corpus extracted from the EPA Spanish Translation Guide (STGPL 2nd ed.).
- **Runtime:** a static, offline-capable Preact PWA serves those packages. There is no runtime server and no runtime LLM.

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
    B --> F[pdf extractor] --> G[segmenter] --> H[matcher]
    E --> H --> I[validators] --> J[(packages + catalog)]
    E --> K[audio builder + human review] --> L[(audio)]
    H --> M[G1 benchmark]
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
| `ev_pipeline.match` | `key(text) -> str`; `match_section(statements, index, templates, engine) -> list[MatchResult]` (pure) | 6 |
| `ev_pipeline.package` | `build(product, label, sections, statements, results) -> ProductPackage`; `validate(pkg)` (exit 6 on breach) | 7 |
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
