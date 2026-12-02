---
inclusion: always
---

# Architecture conventions

Source of truth: `docs/07-system-architecture.md`. Summary for every session:

## Shape (do not change without a DEC entry in docs/20)
- **Build time:** Python 3.11 package `pipeline/ev_pipeline/` with modules `ppls`, `labels`, `snapshot`, `guide`, `pdf`, `segment`, `match`, `package`, `audio`, `cli`. Benchmark in `benchmark/g1/`. MCP servers in `mcp/ev_mcp/`.
- **Runtime:** a **static** PWA in `app/` (Vite + TypeScript strict + Preact + vite-plugin-pwa/Workbox + idb + tesseract.js). It consumes `app/public/data/catalog.json`, `app/public/data/products/{productId}/{labelFileId}.json` and `app/public/audio/{assetId}.mp3`.
- **There is no runtime server and no runtime LLM.** The phone never calls EPA. Do not add a backend, serverless function, analytics SDK or LLM API client.

## Module rules
- `ev_pipeline.match` and `ev_pipeline.guide` matching code are **pure**: no network, file system, clock or randomness. All I/O lives in `cli`, `ppls`, `labels`, `snapshot`, `package`.
- External EPA access goes only through `ev_pipeline.ppls` (JSON) and `ev_pipeline.labels` (PDFs). Label URLs are built **only** from `pdffiles[].pdffile` values in a validated API response. Never guess a URL.
- All persisted documents carry `schemaVersion` and validate against `schemas/*.v1.json`. Canonical JSON (sorted keys, UTF-8) for anything that is hashed.
- Identity fields are separate: `queryRegNo`, `productId` (current `eparegno`), `labelFileId`, `labelRegNo`, `acceptedDate`. Never concatenate or infer one from another in UI code.
- One package = one label file. Never merge statements across label versions.

## Data flow
PPLS JSON → label PDF → page classification → words with bbox → lines → sections → statements (+ `UNPARSED`) → matcher (verified guide corpus only) → validators → package → static hosting → IndexedDB on device.

## Paths
- Docs index: `README.md`.
- Matching spec: `docs/10-spanish-matching-engine.md`.
- Models: `docs/11-domain-data-models.md`.
- Contracts: `docs/12-api-contracts.md`.
- Offline: `docs/13-offline-pwa-and-audio.md`.
