# 08 — Data Sources and Ingestion

Related: [07](07-system-architecture.md) · [11 models](11-domain-data-models.md) · [12 contracts](12-api-contracts.md) · [01 evidence V8, T1–T3](01-evidence-and-traceability.md)

## 1. Sources
| Source | Access | Licence | Evidence |
|---|---|---|---|
| EPA PPLS product API | `GET https://ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}` | US federal work | T1, V8 |
| EPA label PDFs | `GET https://www3.epa.gov/pesticides/chem_search/ppls/{pdffile}` where `pdffile` comes **from the API only** | US federal work | T2 |
| STGPL 2nd ed. (Dec 2024) | `https://www.epa.gov/system/files/documents/2024-12/spanish-translation-guide-sec-editon_dec2024.pdf` (URL verified 200 on 2026-11-25) | US federal work | T3, V11 |
| PNASH Labels Now translations (cross-check only) | deohs.github.io/labelsnow_content | CC BY-NC-SA. **Not committed to the repo** (DEC-012) | E22 |

## 2. PPLS contract (observed 2026-11-26, V8; re-validate before Phase 1 and before each release)
Response: `{"items":[Item, …]}`. Observed one item for `352-384` and for `100-60` (V12).

| Field | Type observed | Meaning | Use |
|---|---|---|---|
| `eparegno` | string `C-P` | **Current** registration of the returned product. May differ from the query (V8: query 352-384 → 61842-55) | `productId` |
| `productname` | string (may contain ®) | Product name | display |
| `product_status` | "Active" / "Inactive" | Status | FR-004 AC6 |
| `product_status_date` | "Month D, YYYY" | Status date | display |
| `signal_word` | "Danger" / "Warning" / "Caution" / … | Registration signal word | corpus selection; display chip (cross-checked against label text) |
| `rup_yn` | "Yes" / "No" | Restricted use | display |
| `active_ingredients[]` | `{pc_code, active_ing, cas_number, active_ing_percent}` | Actives | display |
| `companyinfo[]` | `{name, …}` | Registrant | display (name only) |
| `transfer_flag`, `transfer_history[]` | `{previous_eparegno, previous_company, transferred_date}` | Transfers | DATA-004 aliases |
| `pdffiles[]` | `{epa_reg_num, pdffile, pdffile_accepted_date}` | **Label versions**; `epa_reg_num` per file may be old or new | FR-005; DATA-002 |
| `altbrandnames[]`, `inactive_brand_names[]` | `{altbrandname}` | Alternate names | offline search |
| `sites`, `pests`, `types`, `formulations` | arrays | Use info | not displayed in MVP |
| `cancel_flag`, `cancellationreason`, `registereddate` | various | Status detail | stored |

Validation rules (DATA-001):
1. `items` is an array.
2. Every item has a non-empty `eparegno` matching `^\d{1,6}-\d{1,5}(-\d{1,6})?$`.
3. `pdffiles[].pdffile` matches `^\d{6}-\d{5}-\d{8}\.pdf$`.
4. `pdffile_accepted_date` parses as `%B %d, %Y`.

Unknown extra fields are kept in the raw snapshot and logged as `SCHEMA_DRIFT_INFO`. A missing required field → `SCHEMA_DRIFT_ERROR` → product excluded.

## 3. Identifiers (SAFE-004)
| Identifier | Example | Notes |
|---|---|---|
| `queryRegNo` | `352-384` | What the user or container shows |
| `productId` | `61842-55` | Current `eparegno` |
| `labelFileId` | `061842-00055-20250729` | `pdffile` without `.pdf`; encodes company, product and stamped date |
| `labelRegNo` | `61842-55` or `352-384` | `pdffiles[].epa_reg_num`, printed on that version |
| `acceptedDate` | `2025-07-29` | ISO-normalized `pdffile_accepted_date` |

Alias map (DATA-004): for each item, map {`eparegno`, every `transfer_history.previous_eparegno`, every distinct `pdffiles.epa_reg_num`} → `productId`. A collision (one alias → ≥2 products) is kept as multi-valued, and the app forces a choice (FR-004 AC3).

## 4. Label PDFs (DATA-002)
- **Never construct or guess a URL.** Only `pdffile` values from a validated API response are fetched. T2 showed a guessed name returning 404.
- Store: `snapshot/{datasetVersion}/labels/{pdffile}`, `sha256`, `bytes`, `fetchedAt`, `httpStatus`, `contentType`.
- Reject when the content type is not PDF, the size exceeds 50 MB, or the file doesn't start with `%PDF`.
- The stamped PDF begins with EPA's acceptance letter pages (observed T5). The segmenter must treat letter pages as non-label content ([09 §4](09-pdf-parsing-and-segmentation.md)).

## 5. Politeness, retries, caching (DATA-007)
- ≤ 1 request/s globally; `User-Agent: EtiquetaViva-pipeline/<version> (+repo URL)`. No personal contact data, per privacy policy.
- Timeouts: connect 10 s, read 60 s for JSON and 180 s for PDFs. Retries: 3, exponential backoff of 2 s, 4 s, 8 s on 429, 5xx and timeouts. Never retry on 404.
- HTTP caching: a snapshot is immutable once written. Re-fetch creates a new dataset version.

## 6. Snapshots and versioning (DATA-003, DATA-008)
`snapshot/{datasetVersion}/manifest.json`:
```json
{
  "schemaVersion": "1.0.0",
  "datasetVersion": "2026-11-27T10-00Z-g1",
  "createdAt": "2026-11-27T10:00:00Z",
  "tool": {"ev_pipeline": "0.1.0", "python": "3.11.x", "pdfplumber": "x.y.z"},
  "products": [{"queryRegNo": "352-384", "productId": "61842-55",
                "rawResponseSha256": "…", "fetchedAt": "…"}],
  "labels": [{"labelFileId": "061842-00055-20250729", "sha256": "…", "bytes": 0}],
  "guide": {"edition": "STGPL-2e-2024-12", "sha256": "…", "corpusVersion": "1.0.0"}
}
```
Values shown are **illustrative**; real hashes are produced by the run.

## 7. Refresh policy (DATA-015, NFR-011)
- Before each release, re-query PPLS for every catalog product.
- If a newer `pdffile` exists, the release report lists it. The new version is processed **and** must pass the regression corpus before replacing the default.
- The old version stays selectable (FR-005).
- The guide page (V11) is checked for a new edition. A new edition triggers DEC-008 review; no auto-upgrade.

## 8. Guide ingestion
Details in [10 §2](10-spanish-matching-engine.md). Every entry needs a human verification record (DATA-006) before the matcher may use it.

## 9. Snapshot storage in the repo
- PDFs are large. G1 corpus PDFs are committed under `benchmark/g1/corpus/pdfs/` (20 files, expected tens of MB) so the benchmark can be reproduced offline. A Git LFS decision is open (DEC-013).
- Release catalog PDFs beyond G1 are not committed. Their hashes are in the manifest.
