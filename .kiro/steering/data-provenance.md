---
inclusion: fileMatch
fileMatchPattern: ["pipeline/ev_pipeline/ppls/**", "pipeline/ev_pipeline/labels/**", "pipeline/ev_pipeline/snapshot/**", "pipeline/ev_pipeline/guide/**", "pipeline/ev_pipeline/package/**", "data/**", "benchmark/**", "snapshot/**"]
---
# Data provenance and EPA source handling

Details: `docs/08` (sources, PPLS contract), `docs/10` §2 (guide ingestion), `docs/11` (models), `docs/16` (G1).

## EPA PPLS and label PDFs
- PPLS JSON: `GET https://ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}`. Label PDFs: `https://www3.epa.gov/pesticides/chem_search/ppls/{pdffile}`, with `pdffile` taken **only** from a validated PPLS response. A guessed file name has returned 404 before.
- Validate before use: `items` is an array; `eparegno` matches `^\d{1,6}-\d{1,5}(-\d{1,6})?$`; `pdffile` matches `^\d{6}-\d{5}-\d{8}\.pdf$`; `pdffile_accepted_date` parses as `%B %d, %Y`. A missing required field is `SCHEMA_DRIFT_ERROR` and the product is excluded.
- A query number can resolve to a different current product (352-384 → 61842-55). Keep `queryRegNo`, `productId`, `labelFileId`, `labelRegNo`, `acceptedDate` as separate fields.
- Politeness: ≤ 1 request/s, descriptive User-Agent with no personal data, timeouts connect 10 s / read 60 s (JSON) or 180 s (PDF), no retry on 404.
- Accept a PDF only if content-type is PDF, size ≤ 50 MB, and the body starts with `%PDF`. Store SHA-256, bytes, fetch time, HTTP status.
- A snapshot is immutable. A re-fetch creates a new dataset version.
- EPA-stamped PDFs begin with acceptance-letter pages. Treat them as non-label content, but record them.

## Guide corpus (STGPL 2nd ed., Dec 2024)
- Pin the guide PDF by SHA-256 in `data/guide/STGPL-2e-2024-12/source.json`. Check edition currency at each release. A new edition triggers DEC-008 review, never an auto-upgrade.
- Extraction output starts as `NEEDS_MANUAL`. Only a human sets `VERIFIED`, with `verifiedBy` (a role, not a person's name) and `verifiedAt`.
- English and Spanish quote counts must match per table row, otherwise the entry stays `NEEDS_MANUAL`.
- Same normalized English with different Spanish is `AMBIGUOUS_IN_GUIDE` and is never matched.
- Templates stay inactive until a human sets `templateVerified = true` with an approved instantiation rule (DEC-008).
- PNASH Labels Now translations (CC BY-NC-SA) are cross-check only and are never committed (DEC-012).

## Benchmark data (G1)
- Corpus manifest is frozen before any gold file exists. Gold, audit and manifest are not edited after first results, except documented annotation errors approved by the reviewer.
- The coverage denominator is every human-identified eligible statement, including ones the parser failed to extract.
- Results record corpus manifest hash, gold hash, engine version, corpus version, seed `20261126`.
- Never fabricate labels, gold, audit verdicts, or metrics. Pending human work is reported as PENDING.

## Every persisted artifact
Carries `schemaVersion`, input hashes, tool versions and a timestamp (DATA-008). Canonical JSON for anything hashed.

## Spanish source provenance (ADR-002)
- Guide records carry Guide edition/PDF hash/section/page/entry ID, human verification role/date, exact label English page/span and deterministic guard results. Guide worker publication requires G1 PASS.
- Official product-specific records carry exact product ID, official document/label ID and date, source URL, original document SHA-256/bytes, extraction method/state, English and Spanish pages/spans, and a human association confirmation. Similar registrations or versions never substitute.
- Human-reviewed records carry exact label/statement/hash, translator assignment/submission, independent reviewer decision, disagreement/adjudication where applicable, authorized approval and immutable audit hashes.
- Official-label and human-reviewed counts stay separate from G1 and Guide coverage.
