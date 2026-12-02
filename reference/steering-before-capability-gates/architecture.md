---
inclusion: always
---
# Architecture and engineering conventions

Source of truth: `docs/07-system-architecture.md`. Changing the shape below needs a DEC entry in `docs/20`.

## Shape
- **Build time:** Python 3.11 package `pipeline/ev_pipeline/` with modules `ppls`, `labels`, `snapshot`, `guide`, `pdf`, `segment`, `match`, `package`, `audio`, `cli`. Benchmark in `benchmark/g1/`. MCP servers in `mcp/ev_mcp/` (later phase).
- **Runtime:** a **static** PWA in `app/` (Vite, TypeScript strict, Preact, vite-plugin-pwa/Workbox, idb, tesseract.js). It reads `app/public/data/catalog.json`, `…/products/{productId}/{labelFileId}.json`, `app/public/audio/{assetId}.mp3`.
- **No runtime server, no runtime LLM, no analytics.** The phone never calls EPA. Do not add a backend, serverless function, analytics SDK, or LLM client.

## Module rules
- `ev_pipeline.match` is **pure**: no network, file system, clock, randomness, or subprocess. `ev_pipeline.guide` matching/index code is pure too. All I/O lives in `cli`, `ppls`, `labels`, `snapshot`, `package`, and guide ingestion.
- External EPA access only through `ev_pipeline.ppls` (JSON) and `ev_pipeline.labels` (PDFs). Label URLs are built **only** from `pdffiles[].pdffile` values of a validated response. Never guess a URL.
- Persisted documents carry `schemaVersion` and validate against `schemas/*.v1.json`. Anything hashed uses canonical JSON (sorted keys, UTF-8).
- Identity fields stay separate: `queryRegNo`, `productId`, `labelFileId`, `labelRegNo`, `acceptedDate`. Never derive one from another in UI code.
- One package = one label file.

## Data flow
PPLS JSON → label PDF → page classification → words with bbox → lines → sections → statements (+ `UNPARSED`) → matcher (VERIFIED corpus only) → validators → package → static hosting → IndexedDB.

## Integration ownership
The main agent owns cross-module interfaces and schema changes. Specialised agents (`.kiro/agents/`) work inside their module and escalate interface changes.

## Paths
Docs index `README.md`. Matching `docs/10`. Models `docs/11`. Contracts `docs/12`. Offline `docs/13`. Tests `docs/15`. G1 protocol `docs/16`.
