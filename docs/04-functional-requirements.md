# 04 — Functional Requirements (detail and acceptance criteria)

Related: [02 register](02-product-requirements-document.md) · [06 UX](06-ux-and-interface-specification.md) · [11 models](11-domain-data-models.md) · [15 tests](15-testing-and-verification.md)

Acceptance criteria are written in EARS. Each maps to tests in [15](15-testing-and-verification.md) (IDs in brackets).

## FR-001 Manual Reg. No. entry
Accepted formats (EPA Reg. No. conventions, PPLS help text "enter the entire registration number (including the hyphen with no leading zeroes)", V8/T1):
- `C-P`: company-product, e.g. `352-384`
- `C-P-D`: distributor product, e.g. `1448-113-63288`

Company and product are 1–6 and 1–5 digits respectively, with no leading zeros after normalization.
- AC1 WHEN the user enters text THE SYSTEM SHALL normalize it: strip spaces; map `–`, `—`, `‑`, `.` and ` ` separators to `-`; remove leading zeros per segment; reject letters. [UT-REG-01..06, PBT-REG-01]
- AC2 WHEN the normalized value does not match `^\d{1,6}-\d{1,5}(-\d{1,6})?$` THE SYSTEM SHALL show "Número no válido" and SHALL NOT search.
- AC3 WHEN the value is a Special Local Need number (state prefix, e.g. `CA-…`) THE SYSTEM SHALL show "Los números estatales (SLN) no están incluidos" (DEC-017).
- AC4 The input SHALL use a numeric keypad with a dedicated hyphen key.

## FR-002 Camera OCR
- AC1 WHEN the user taps **Escanear** THE SYSTEM SHALL request camera permission only at that moment, with an explanation screen first.
- AC2 THE SYSTEM SHALL run OCR on-device (tesseract.js; no image leaves the device) with character whitelist `0123456789-–.EPARegNo ` and extract candidates matching `EPA\s*Reg\.?\s*No\.?[:\s]*([\d\s\-–.]+)` and bare `\d{1,6}[-–]\d{1,5}([-–]\d{1,6})?`.
- AC3 THE SYSTEM SHALL return all distinct normalized candidates ranked by (a) preceded by "EPA Reg", (b) OCR confidence. It SHALL never discard a valid-format candidate. [UT-OCR-01..04]
- AC4 IF permission is denied THEN THE SYSTEM SHALL fall back to FR-001 without error loops.
- AC5 IF OCR assets are not cached AND the device is offline THEN THE SYSTEM SHALL disable **Escanear** with an explanation and keep FR-001 available.

## FR-003 Candidate confirmation
- AC1 THE SYSTEM SHALL always show a confirmation screen, even for one candidate. Nothing is preselected when ≥2 candidates exist. [E2E-03]
- AC2 The confirmation screen SHALL show the cropped image region next to each candidate where available.
- AC3 WHEN the user edits a candidate THE SYSTEM SHALL re-validate it per FR-001.

## FR-004 Product identification
Catalog index fields per entry: `queryRegNo` aliases → `productId` (the current `eparegno` from PPLS), `productName`, `companyName`, `status`, `signalWord`, `rup`, `activeIngredients[]`, `transfers[]`.
- AC1 WHEN a confirmed Reg. No. equals a product's current `eparegno` THE SYSTEM SHALL open that product.
- AC2 WHEN it equals a `transfer_history.previous_eparegno` or a `pdffiles[].epa_reg_num` of a product THE SYSTEM SHALL show the transfer banner "Este número (X) fue transferido a Y el {fecha}" and require confirmation. [UT-ALIAS-01, IT-ALIAS-01 using the V8 fixture]
- AC3 WHEN a value maps to ≥2 products THE SYSTEM SHALL list all of them and require a choice. [UT-ALIAS-02]
- AC4 WHEN it is a distributor number `C-P-D` THE SYSTEM SHALL resolve it to base `C-P` only if the catalog build recorded that mapping from PPLS. Otherwise → FR-014.
- AC5 Product name, Reg. No., company, status and actives SHALL be shown as separate labelled fields (SAFE-004).
- AC6 WHEN the product status is not "Active" THE SYSTEM SHALL show "Registro inactivo/cancelado" in red with the PPLS status date.

## FR-005 Label version selection
- AC1 THE SYSTEM SHALL list processed label versions (accepted date + `epa_reg_num` printed on that version) newest first. The default is the newest processed version.
- AC2 THE SYSTEM SHALL require one confirmation tap ("Usar esta versión") before showing statements, with the text "Compare la fecha con su envase si puede".
- AC3 The selected label file name and accepted date SHALL stay visible on every statement screen (SAFE-005).
- AC4 Statements from different label files SHALL NEVER be merged on screen. [PBT-PKG-02]

## FR-006 Safety-section navigation
Sections, in label order: Signal word · Keep out of reach of children · Restricted Use statement · Misuse statement · First aid · Precautionary statements (hazards to humans and domestic animals) · Personal protective equipment · Environmental hazards · Physical/chemical hazards · Storage and disposal · Agricultural use requirements (REI; unmatched only).
- AC1 Only sections present in the package are shown. Each shows a count "X con traducción / Y sin traducción".
- AC2 First aid SHALL be reachable in one tap from the product screen.

## FR-007 Matched statement display
- AC1 WHEN a statement has `status = MATCHED_EXACT | MATCHED_TEMPLATE` THE SYSTEM SHALL show the Spanish string from the package exactly as stored (no casing or punctuation changes), with the English source beneath in smaller text.
- AC2 The app SHALL re-verify at render time that the Spanish string's SHA-256 equals `guideEntry.esSha256` (or the template instantiation hash) recorded in the package. On mismatch it SHALL render the statement as unmatched and log locally (SAFE-001). [UT-RENDER-01]

## FR-008 Unmatched statement display
- AC1 WHEN a statement has any non-matched status THE SYSTEM SHALL show the English text and the exact notice "Sin traducción oficial disponible en esta guía." and no Spanish rendering of the content. [UT-RENDER-02, PBT-RENDER-01]
- AC2 `UNPARSED` regions SHALL be shown as "Texto de la etiqueta que no pudimos leer automáticamente — vea la etiqueta, página N" with the page number.

## FR-009 Source inspection
- AC1 THE SYSTEM SHALL show, per statement:
  - the label file name, accepted date, page and (if available) bbox highlight snapshot;
  - the English source text;
  - the guide edition, section, page and entry ID;
  - the guide English and the guide Spanish;
  - the match type;
  - the template slot values;
  - the engine version.
- AC2 It SHALL be reachable in ≤1 tap from any statement.

## FR-010 Audio playback
- AC1 Play buttons appear only for statements whose package entry includes `audioAssetId` AND whose asset hash validates (SAFE-017).
- AC2 Controls: play/pause per statement, "Escuchar sección" sequential play, speed 0.75×/1×. No autoplay.
- AC3 IF audio is not cached THEN the button SHALL be hidden (not disabled-with-error) and text is unaffected.

## FR-011 Offline package management
- AC1 "Guardar en el teléfono" downloads the package JSON + its audio + verifies hashes before marking it saved.
- AC2 The list view shows saved products, package build date, size, and "Eliminar".
- AC3 THE SYSTEM SHALL call `navigator.storage.persist()` on the first save and show storage estimate figures.
- AC4 A partial download SHALL leave no partially-visible product (atomic commit). [OFF-04]

## FR-012 Offline search
Search the cached catalog index (Reg. No. prefix, product name substring, accent- and case-insensitive) with no network. [OFF-03]

## FR-013 Coverage disclosure
Product screen: "N de M frases de seguridad tienen traducción oficial de la guía de la EPA." M counts all extracted eligible statements, including `UNPARSED` regions as statements.

## FR-014 Missing product
See [03](03-user-personas-and-user-journeys.md) J-HAN-3. Never show a "closest product".

## FR-015 Printable reference sheet (Phase 5)
Print CSS view: product identity block (FR-004 fields); label file + date; statements as in FR-007/008; source references in compact form; footer per SAFE-014. A4 and Letter. [E2E-15]

## FR-016 QR companion card (Phase 5)
- A separate card (not the 170.409 sign) with a QR code encoding the app URL `…/#/p/{productId}/{labelFileId}` plus human-readable Reg. No. and product name, and the SAFE-014 footer.
- AC: the QR payload contains no personal data.
- The card is never styled like the red-circle warning sign (V9).

## FR-017 Preload list (Phase 5)
- QR/URL encoding `…/#/preload?ids=…` (max 20 products).
- The worker's phone shows the list and a size total and asks before downloading.
- Results are shown per product.

## FR-018 REI / Agricultural Use Requirements
- AC1 Statements in this section SHALL always be `status = OUT_OF_GUIDE_SCOPE`, rendered per FR-008 with an additional static line: "Para saber cuándo puede volver a entrar, siga los letreros y las instrucciones de su empleador."
- AC2 THE SYSTEM SHALL NOT compute, display or store countdowns, timers, expiry times or "safe" states (SAFE-013). [UT-REI-01, PBT-REI-01: no package field named or typed as an expiry/countdown]
- **Wording verification needed:** the static line in AC1 is app UI text, not label translation. It must be reviewed under DEC-006 before release.

## FR-019 UI language
UI chrome is Spanish by default; an English toggle changes only the chrome. Safety content is unaffected.

## FR-020 Limitations screen
Shown on first run and from the menu. Contents: what the app is and isn't; "La etiqueta es la ley"; coverage is partial; no REI help; Spanish only; data sources with dates.

## FR-021 Staleness indicator
Shows `package.builtAt` and `package.pplsCheckedAt`. A yellow banner appears when either is > 30 days old (proposed, DEC-001-adjacent; SAFE-015).
