---
inclusion: always
---
# Architecture and engineering conventions

Source of truth: `docs/07-system-architecture.md`. Changing the shape below needs a DEC entry in `docs/20`.

## Shape
- **Build/publish pipeline:** Python 3.11 package `pipeline/ev_pipeline/` with modules `ppls`, `labels`, `snapshot`, `guide`, `pdf`, `segment`, `match`, `translate`, `package`, `audio`, `employer`, `cli`. Benchmark in `benchmark/g1/`.
- **Internal review/publishing service:** `pipeline/ev_service/` (FastAPI + SQLite) owns authentication, source-specific human review, append-only audit and static publication. It is an operator tool, not a worker runtime dependency.
- **Worker runtime:** a **static** PWA in `app/` (Vite, TypeScript strict, Preact, vite-plugin-pwa/Workbox, `idb`, local OCR assets when available). It reads only published catalog/package/document/audio files.
- **No worker-facing runtime server, no runtime LLM, no analytics.** The phone never calls EPA or the review service. Do not add serverless worker dependencies, analytics SDKs or LLM clients.

## Module rules
- `ev_pipeline.match` is **pure**: no network, file system, clock, randomness, or subprocess. `ev_pipeline.guide` matching/index code is pure too. All I/O lives in `cli`, `ppls`, `labels`, `snapshot`, `package`, and guide ingestion.
- External EPA access only through `ev_pipeline.ppls` (JSON) and `ev_pipeline.labels` (PDFs). Label URLs are built **only** from `pdffiles[].pdffile` values of a validated response. Never guess a URL.
- Persisted documents carry `schemaVersion` and validate against `schemas/*.v1.json`. Anything hashed uses canonical JSON (sorted keys, UTF-8).
- Identity fields stay separate: `queryRegNo`, `productId`, `labelFileId`, `labelRegNo`, `acceptedDate`. Never derive one from another in UI code.
- One package = one label file.

## Data flow
PPLS JSON → exact label/official source PDF → page classification → words with bbox → lines → sections → statements (+ `UNPARSED`) → source-specific resolver:
- Guide exact/template (VERIFIED corpus only; G1 release gate),
- official product/version Spanish document (human-confirmed association),
- independently reviewed human translation,
→ validators → one-label package → static publication → PackageStore/RenderGuard → IndexedDB.

The three source pathways keep distinct status, provenance and approval records (ADR-002). They are never collapsed into a generic verified boolean or a combined coverage percentage.

## Integration ownership
The main agent owns cross-module interfaces and schema changes. Specialised agents (`.kiro/agents/`) work inside their module and escalate interface changes.

## Paths
Docs index `README.md`. Matching `docs/10`. Models `docs/11`. Contracts `docs/12`. Offline `docs/13`. Tests `docs/15`. G1 protocol `docs/16`.
