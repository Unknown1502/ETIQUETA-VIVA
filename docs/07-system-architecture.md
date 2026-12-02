# 07 — System Architecture

Related: [08 ingestion](08-data-sources-and-ingestion.md) · [09 parsing](09-pdf-parsing-and-segmentation.md) · [10 matcher](10-spanish-matching-engine.md) · [11 models](11-domain-data-models.md) · [13 offline](13-offline-pwa-and-audio.md) · [18 ops](18-deployment-and-operations.md)

## 1. Decision: build-time pipeline + static offline PWA (no runtime server)
| Option | Pros | Cons | Verdict |
|---|---|---|---|
| **A. Build-time Python pipeline → static packages → static PWA** | Smallest moving parts; deterministic; judging demo has no EPA dependency (NFR-006); best PDF tooling in Python; audit artifacts reviewable in git | Only catalog products are available | **Selected (MVP)** |
| B. A + online processing API (serverless) | "Any label on demand" | Server, CORS and cost; live EPA dependency; more attack surface; the safety engine runs unattended on new labels with no human audit | Future (DEC-010) |
| C. Engine ported to TypeScript, in-browser PDF parsing | No server | Two engine implementations to keep equivalent; pdf.js text order differs from pdfplumber; heavier on low-end phones | Rejected |

Rationale anchors:
- T1 shows CORS behaviour is unverified, so browser-direct calls to EPA cannot be relied on.
- Safety: every package that ships has passed the matcher validators and the regression corpus (SAFE-019).

## 2. Component overview
```mermaid
flowchart LR
  subgraph BuildTime["Build time (developer machine / CI) — Python 3.11"]
    PPLS[ppls client] --> SNAP[(snapshot store)]
    PDFDL[label downloader] --> SNAP
    GUIDE[guide ingester] --> GC[(guide corpus JSON + verification log)]
    SNAP --> EXT[pdf extractor]
    EXT --> SEG[section + statement segmenter]
    SEG --> MATCH[deterministic matcher]
    GC --> MATCH
    MATCH --> VAL[package validator]
    VAL --> PKG[(product packages + catalog index)]
    GC --> TTS[audio builder] --> AUD[(audio assets + manifest)]
    BENCH[G1 benchmark runner] --> RES[(results JSON + audit report)]
    MATCH --> BENCH
  end
  subgraph Static["Static hosting (HTTPS)"]
    SHELL[PWA shell] 
    PKG2[/data/index.json, /data/packages/…, /data/labels/…pdf/]
    AUD2[/audio/…/]
  end
  PKG --> PKG2
  AUD --> AUD2
  subgraph Device["Phone (designed for offline use; not device-verified, GATE-002)"]
    SW[service worker] --> CACHE[(Cache Storage: app shell only; OCR assets and audio planned)]
    UI[Preact UI] --> IDB[(IndexedDB: catalog, packages, label PDFs)]
    UI --> OCR[tesseract.js worker]
    UI --> SW
  end
  Static --> SW
```

## 3. Component responsibilities
| Component | Language/lib | Responsibility | Owns requirements |
|---|---|---|---|
| `ev_pipeline.ppls` | Python, `httpx` | Fetch and validate PPLS JSON; record provenance | DATA-001, 004, 007, 008 |
| `ev_pipeline.labels` | Python, `httpx` | Download PDFs by API filename; hash | DATA-002 |
| `ev_pipeline.snapshot` | Python | Dataset version manifest | DATA-003, 015 |
| `ev_pipeline.guide` | Python, `pdfplumber` | Parse STGPL tables → corpus; template compilation; verification log | DATA-005, 006 |
| `ev_pipeline.pdf` | Python, `pdfplumber` (pdfminer.six) | Words with page and bbox; reading order; columns | DATA-009 |
| `ev_pipeline.segment` | Python | Sections; statements; list/table structure; `UNPARSED` capture | DATA-010, 011 |
| `ev_pipeline.match` | Python (pure, no I/O) | Normalization, exact/template matching, guards, audit records | DATA-012, SAFE-001/006–012 |
| `ev_pipeline.package` | Python, `jsonschema` | Package assembly, canonical JSON, validators, integrity hash | DATA-013, SAFE-005/016, NFR-009 |
| `ev_pipeline.audio` | Python + TTS engine (DEC-003) | Audio per guide Spanish string; manifest with hashes | DATA-014, SAFE-017 |
| `benchmark/g1` | Python | G1 runner, metrics, report | GATE-001 |
| `app/` | TypeScript, Preact, Vite, `vite-plugin-pwa` (Workbox), `idb`, `tesseract.js` | UI, storage, OCR, audio, offline | FR-*, NFR-* |
| `mcp/` | Python, `mcp` SDK | Kiro MCP servers for PPLS lookups and guide search (dev tooling) | KIRO-005 |
| `power/` | Agent Plugins format | Reusable label-verification power | KIRO-006 |

Technology choices:
- **pdfplumber** (MIT) over PyMuPDF: AGPL licensing avoided (DEC-016). Poppler `pdftotext` is used only as a diagnostic cross-check (T3/T6).
- **Preact** (~4 KB) for low-end phones; the React-compatible ecosystem eases hiring (DEC-015).
- **tesseract.js** (Apache-2.0) runs fully on-device, which serves privacy (NFR-007) and offline use.

Not yet installed locally: `pdfplumber`/`pdfminer` (checked 2026-11-26). Present: `hypothesis`, `jsonschema`, `mcp`, `pytest`; Node 22.17.1, npm 11.5.2.

## 4. Data flow: one product
```mermaid
sequenceDiagram
  participant Dev as Developer/CI
  participant P as ppls client
  participant E as EPA PPLS API
  participant L as label downloader
  participant S as segmenter
  participant M as matcher
  participant V as validator
  Dev->>P: build --reg 352-384
  P->>E: GET /cswu/ppls/352-384
  E-->>P: {items:[{eparegno:"61842-55", pdffiles:[…]}]}
  P->>P: schema check, alias map (352-384→61842-55)
  P->>L: pdffile "061842-00055-20250729.pdf"
  L->>E: GET www3.epa.gov/…/061842-00055-20250729.pdf
  L-->>S: PDF bytes + sha256
  S->>M: statements (page,bbox,section,text)
  M->>M: normalize → exact → template → guards
  M-->>V: MatchResults + AuditRecords
  V->>V: SAFE invariants; fail ⇒ no package
  V-->>Dev: products/61842-55/061842-00055-20250729.json
```

## 5. Trust boundaries
| Boundary | Untrusted input | Controls |
|---|---|---|
| TB-1 EPA API → pipeline | JSON (schema may drift) | Strict schema validation; unknown fields logged; required fields enforced (DATA-001) |
| TB-2 Label PDF → extractor | Arbitrary PDF content | pdfplumber in a subprocess with a timeout; size cap 50 MB; no JS execution; text treated as data |
| TB-3 STGPL PDF → corpus | Parsing errors | Human verification of every entry (DATA-006) |
| TB-4 Static host → device | Tampered or partial files | SHA-256 per package and audio checked on device (SAFE-016/017); HTTPS |
| TB-5 Camera → OCR | Misreads | Mandatory confirmation (FR-003) |
| TB-6 URL/QR params → app | Crafted IDs | IDs validated against the catalog regex; unknown → FR-014 |

## 6. Offline architecture
See [13](13-offline-pwa-and-audio.md). The service worker precaches the application shell only and never caches `data/**` (DEC-026). The catalog index is fetched by the app, hash-checked and stored in IndexedDB on each online load. A package and its source PDF are downloaded only when the user confirms and saves a product, verified by content hash and SHA-256, and stored atomically in IndexedDB. Audio (planned, GATE-003) would use Cache Storage.

## 7. Failure handling
| Failure | Where | Behaviour |
|---|---|---|
| PPLS 5xx/timeout | build | Retry ×3 with backoff, then mark the product `FETCH_FAILED` in the run report; the previous snapshot is kept |
| PDF parse crash/timeout | build | Product marked `PARSE_FAILED`; no package |
| Any SAFE validator failure | build | No package; the run fails if the product is in the release catalog |
| Hash mismatch | device | SAFE-016 refuse |
| Storage quota exceeded | device | FR-011 message; no partial save |
| OCR worker crash | device | Fall back to FR-001 |
