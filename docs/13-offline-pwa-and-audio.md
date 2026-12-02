# 13 — Offline PWA and Audio

Related: [07](07-system-architecture.md) · [11 models](11-domain-data-models.md) · [12 §3–4](12-api-contracts.md) · [15 OFF-*/AUD-*](15-testing-and-verification.md)

> **Rule F.** No document, video, store page or UI text may say the app "works offline" until GATE-002 passes on real devices with airplane mode. Until then, say "diseñada para funcionar sin señal (en pruebas)".

## 1. Storage layout on device
| Store | Technology | Contents | Eviction behaviour |
|---|---|---|---|
| App shell | Cache Storage via Workbox precache (`vite-plugin-pwa`, `injectManifest` strategy) | HTML, JS, CSS, icons, web manifest; i18n is bundled into the JS. **Never** `data/**` (DEC-026) | Versioned by build hash |
| OCR assets | Cache Storage `ev-ocr-v{n}` | tesseract.js worker, wasm core, `eng` traineddata (size measured in Phase 4; NFR-002 budget 6 MB) | Downloaded on first **Escanear** with consent; re-downloadable |
| Catalog index | IndexedDB `ev` store `catalog` | `catalog.v1` | Refreshed when online and `datasetVersion` changes |
| Product packages | IndexedDB store `packages`, key `{productId}/{labelFileId}` | `product-package.v1` + `savedAt` | Only on user removal; `navigator.storage.persist()` requested |
| Source documents (label PDFs) | IndexedDB store `documents`, same key | PDF blob + SHA-256 + byte length | Saved and removed together with the package |
| Audio | Cache Storage `ev-audio-v1`, keyed by URL `/audio/{assetId}.mp3` | MP3 | Removed with the product if not shared by another saved product (reference count in IndexedDB) |

iOS Safari may evict storage for sites not added to the Home Screen, and behaviour varies by version (DEC-004). The UI therefore asks iOS users to "Agregar a pantalla de inicio" before saving products. Verified behaviour is recorded in the device matrix ([15 §6](15-testing-and-verification.md)).

## 2. Service worker (implemented behaviour, DEC-026; `app/src/service-worker.ts`)
- **Precache: application shell only.** This is the Workbox `injectManifest` manifest: `index.html`, `manifest.webmanifest`, hashed `assets/*.js|css|svg|webmanifest` and `icons/*`. `vite.config.ts` excludes `data/**`. `npm run build` runs `app/scripts/verify-precache.mjs`, which fails the build if any entry is under `data/`, is a PDF, or is outside the shell allow-list.
- Navigation requests use NetworkFirst (cache `ev-navigation-v1`) with a 3 s timeout, falling back to the cached shell. Navigations to `/data/**` are excluded, so a PDF or package opened directly in the browser is never written to Cache Storage.
- **No route for `/data/**`.** The service worker never caches or answers the catalog index, product packages, label PDFs or statement crops; those requests go to the network.
- `/data/index.json`: fetched by the app (`cache: 'no-store'`), schema- and `indexHash`-checked, then stored in IndexedDB `catalog` by the app. A catalog that fails the check is not stored. Without a network, the app uses its last verified IndexedDB copy. If none exists (a first launch without a connection), the app states that the catalog is not on the device yet and disables search. It never says a product is missing. This is covered by jsdom/fake-indexeddb component tests, not by a real browser or device.
- **Legacy `app/sw.js`** (plain-JS prototype worker; it still caches `/data/index.json` at runtime) is **inactive**. Only the legacy `app/src/main.js` registers it, no page loads that script, and `app/dist` contains neither. `npm run build` fails if `sw.js` or a reference to it reaches `app/dist`. The legacy `python -m ev_pipeline.site` builder copies it, but that builder is not a supported release path ([18](18-deployment-and-operations.md) deploys `app/dist`).
- `/data/packages/*` and `/data/labels/*.pdf`: fetched by the app only when the user confirms the product and downloads it. Both are verified (see §3), then committed to IndexedDB `packages` and `documents` in one transaction (atomic, FR-011 AC4).
- `/audio/*`: **not implemented** (GATE-003, DEC-003). The design is: fetched by the app during save, verified by SHA-256, then `cache.put`; a playback miss hides the button.
- Update flow (**not implemented yet**, task 4.1): new SW waiting → banner "Nueva versión disponible · Actualizar". Never auto-reload mid-reading. The current build calls `skipWaiting()` and `clientsClaim()`.
- `cleanupOutdatedCaches()` removes outdated Workbox precaches on activate.

Offline behaviour is not device-verified. Rule F applies until GATE-002 is PASS.

## 3. Package download protocol (atomic; implemented in `app/src/lib/sync.ts` `downloadProduct`)
```text
downloadProduct(product, label):                       # runs only after explicit identity confirmation by the user
  if label has no documentPath/documentSha256/documentBytes: return NOT_LISTED
  estimate = navigator.storage.estimate(); if usage + label.bytes + label.documentBytes > quota: return QUOTA
  packageBytes = fetch(label.path, no-store); documentBytes = fetch(label.documentPath, no-store)
      on network error: queue for retry, return NETWORK
  pkg = validatePackage(JSON.parse(packageBytes), label)  # schema, statuses, RenderGuard rules, contentHash recomputed and equal to label.contentHash
      on failure: return INTEGRITY (nothing stored)
  if sha256(documentBytes) != label.documentSha256 or != pkg.label.documentSha256 or length != pkg.label.documentBytes:
      return INTEGRITY (nothing stored)
  PackageStore.saveVerified(package, document)           # one IndexedDB transaction: packages + documents, clears the queue entry
  navigator.storage.persist()
```
Every read goes through `PackageStore.readVerified`, which re-checks the package and document hashes before the reader renders anything.

**Statement evidence (N2).** A statement may carry English-only `evidence`:
- a box, or `bboxStatus: UNAVAILABLE` with a reason and no box or crop;
- the source document ID and its hash;
- the page index;
- a crop and a full-page image, each with its SHA-256.

During the same explicit download, each referenced image is fetched once, checked against its SHA-256 and committed with the package (IndexedDB `evidence`, DB version 2). It is checked again before "See it on the label" shows it. Spanish cell crops are restricted reviewer evidence and are rejected in worker packages.

**Derived page-range extract (N4, DEC-027).** When a label file is a container PDF that also holds a reviewer-only document (the Paraquat file holds the 2018 bilingual supplement on pages 41–49), the offline document is a derived extract of the worker-accessible page range, never the container. The package label keeps the label file identity (`sha256` = container) and adds `documentKind: DERIVED_PAGE_EXTRACT`, `documentSha256`/`documentBytes` of the extract itself, `documentParentSha256` (the container) and `documentPageRange`. Both validators (Python `validate_package`, TS `validatePackage`) reject a package whose offline document is a container holding a reviewer-only document (`COMPOSITE_DOCUMENT`), a derived extract that reuses the container hash or lacks its parent, range or disclosure, and a source document that names its hash only `sha256` instead of `containerSha256`. The worker UI labels the file "derived extract" and never offers the container or the EPA URL that serves it. Worker evidence is the English crop only; no bilingual full-page image is published.

## 4. Offline search (FR-012)
An in-memory index is built from the IndexedDB catalog at start. Keys: aliases (exact, prefix) and product names/alt names folded with NFKD, accent-stripped, lowercased. Results show "Guardado" / "No guardado".

## 5. Missing-product behaviour
[03 J-HAN-3](03-user-personas-and-user-journeys.md), [06 §8](06-ux-and-interface-specification.md). Never fetch from EPA on device.

## 6. Audio
### 6.1 What is voiced
Only **verified guide Spanish strings** (`GuideEntry.es`), plus verified template instantiations if templates are enabled. The set is finite: one audio asset per distinct Spanish string. The English source is never voiced. UI chrome voice prompts are out of MVP.

### 6.2 Generation (DATA-014)
Engine: **open, DEC-003**.

| Option | Pros | Cons / unknowns |
|---|---|---|
| Amazon Polly (es-US / es-MX neural voices) | Good quality; AWS is the sponsor | Needs an AWS account at build time; **terms for storing and redistributing output must be checked** before use |
| Piper TTS (open source, offline) | No cloud; reproducible | Voice-model licences vary per voice; quality must be judged |
| Human recording (native speaker) | Highest trust | Time; 1 speaker × N strings |
| Browser `speechSynthesis` | Zero build | Voice availability differs per device and is often missing offline → **not acceptable as the primary path** |

Format: MP3, mono, 22.05 kHz, 48 kbps (proposed; chosen for universal decoding on Android and iOS). Loudness normalized to −16 LUFS ±1 (proposed). File name = `assetId` (content-addressed, [11](11-domain-data-models.md)).

### 6.3 Review (GATE-003)
- ≥1 native Spanish speaker listens to **every** asset in the release catalog.
- Each asset gets APPROVED or REJECTED, with reasons such as mispronunciation, chemical names, or numerals.
- Reviewer role and date are recorded in `audio-manifest.json`. Only APPROVED assets ship.
- A text/audio binding check verifies that `assetId == sha256(entryId+"\n"+esSha256)[:16]` for every asset (SAFE-017).

### 6.4 Playback controls (FR-010)
Play/pause per statement; "Escuchar sección" plays matched statements in order and skips unmatched ones with a short spoken "Sin traducción" only if that phrase itself is an approved asset (otherwise silence). Speed 0.75× / 1×. Audio uses the `<audio>` element. Playback stops on route change.

## 7. Offline test protocol (summary; full cases OFF-01…08 in [15](15-testing-and-verification.md))
1. On device A (Android/Chrome) and device B (iPhone/Safari, Home-Screen installed): online, open the app and save 3 products.
2. Turn on airplane mode, force-close the app, reopen.
3. Run J-HAN-1 and J-WRK-1 fully, including audio.
4. Record a screen video and the network panel (remote devtools) showing no failed requests.
5. Restart the device and repeat.
6. Only then set GATE-002 = PASS in [20](20-open-decisions-and-risks.md) with links to the evidence.
