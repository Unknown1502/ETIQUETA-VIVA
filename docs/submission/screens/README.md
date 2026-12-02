# Screenshots: what each one shows

These images were captured automatically in **headless desktop Chrome 158** with a 412 × 915 viewport:

- 9 by `app/e2e/n4_e2e.py` (N4, 2026-11-28; results in `reports/implementation/n4-browser-e2e.json`);
- 1 by `app/e2e/pdf_viewer_check.py` (N5, 2026-11-28; results in `reports/implementation/n5-pdf-viewer-check.json`).

None was taken on a phone, and none should be captioned as a phone screenshot. "Offline" in these images is Chrome's emulated offline mode, not a device test. The images are evidence and are not edited.

Points that apply to several images:

- The UI language is Spanish except in `n4-e-transfer-352-384-en.png`. The only Spanish on screen is interface text and the exact notice "Sin traducción oficial disponible en esta guía."; no Spanish safety text appears.
- All Paraquat statement rows come from the **2018-08-31 bilingual supplement** (document `087290-00035-20220824-supplement-2018-08-31`, pages 42–49), not from the 2022 main-label pages. The reader's rows don't name their source document; the evidence view does.
- Long SHA-256 values run past the edge of their cards on this narrow screen (cosmetic).
- A leftover "Cargando…" placeholder from `app/index.html` stays at the bottom of the page in the full-page captures (cosmetic; it is not a loading state).

| File | Bytes | SHA-256 (first 12) | What it shows | Notes |
|---|---:|---|---|---|
| `n4-a-search-fbn-paraquat-3-sl.png` | 39,703 | `659258537ca4` | Search for "FBN Paraquat 3 SL": one result, WILLOWOOD PARAQUAT CONCENTRATE, EPA 87290-35, identified as that product's brand name | Online. Nothing selected yet |
| `n4-a-confirm-paraquat.png` | 213,942 | `3fe0fe2442a8` | Full-page confirmation screen. Confirming with no box ticked has been refused. Shows both source documents: the main label file (2022-08-24, pages 1–40, with the derived-extract notice) and the bilingual supplement (2018-08-31, pages 41–49, reviewer-only). The printed approval-notation date 2018-11-14 is labelled as not an EPA review of the Spanish text | Rendered 647 px wide because long hashes overflow. "Cargando…" placeholder at the bottom |
| `n4-b-first-aid-english-crop.png` | 41,023 | `aa3829017df5` | The FIRST AID heading row: English text, the exact notice and the "Pendiente de revisión humana" chip. Evidence view: source document `…-supplement-2018-08-31`, page 48, container hash, the English crop and its hash, reviewer-only notice for the full page | Text has no `(cid:120)` marker |
| `n4-b-derived-extract-disclosure.png` | 46,558 | `ab4e620beccb` | Top of the reader: "EPA 87290-35 · 2022-08-24 · 087290-00035-20220824" (the label file and its accepted date), the derived-extract box with the extract's hash and the source PDF's hash, and the button that opens the extract | The PRECAUTIONARY row below the box comes from the 2018 supplement (page 42), not from the extract |
| `n4-c-english-notice-reason-chip.png` | 43,716 | `5d70d690e4a3` | The first PRECAUTIONARY row ("NEVER TRANSFER THIS PRODUCT INTO FOOD OR BEVERAGE CONTAINERS…"), with the exact notice and the reason chip as separate elements | Row from the 2018 supplement, page 42 |
| `n4-d-offline-reader-crop.png` | 45,608 | `8e56d8e9a277` | After an emulated-offline reload, the saved package's evidence view for the FIRST AID heading row (supplement page 48) | The status bar is scrolled out of view, so the image itself does not show the offline state; the run's checks do. The next row, partly visible, begins with the `(cid:120)` text-layer marker. Not recommended for the gallery without a caption |
| `n4-e-transfer-352-384-es.png` | 44,751 | `19ec6b5496af` | Transfer banner for `352-384 → 61842-55` (Spanish UI): "not an alias", date as given in EPA PPLS (12 de enero de 2023 · 2023-01-12), previous company CORTEVA AGRISCIENCE, LLC | |
| `n4-e-transfer-352-384-en.png` | 44,248 | `282e9d645a51` | The same banner in English: "Transfer date (as given in EPA PPLS): 12 January 2023 · 2023-01-12" | |
| `n4-f-first-offline-no-catalog.png` | 37,006 | `bef20fba22df` | First visit with no connection (emulated): offline status, search disabled, "the product catalog is not on this device yet", no saved products | "Cargando…" placeholder at the bottom |
| `n5-pdf-viewer-derived-extract.png` | 73,023 | `f4bd5024f1c6` | Chrome's built-in PDF viewer showing the derived extract after the app's own "open main label extract (pages 1–40)" button was pressed: extract pages 1–2, EPA's letter of 24 August 2022 (Decision 578845) | Desktop Chrome only; phone PDF viewers are untested. The letter, as published by EPA, includes names and contact details of EPA staff and of the registrant's agent |
