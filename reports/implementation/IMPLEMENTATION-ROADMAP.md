# Implementation roadmap

Statuses used everywhere: `IMPLEMENTED`, `TESTED`, `INTEGRATION_VERIFIED`, `HUMAN_REVIEW_REQUIRED`, `DEVICE_VERIFICATION_REQUIRED`, `BLOCKED`, `NOT_IMPLEMENTED`.
A phase is only reported done when its tests ran and passed in this session. Anything needing a person, a phone, an external credential or an unavailable tool is named as such.

## Environment facts that bound the plan
Node 22 and npm are present (PWA modules tested with `node --test`). FastAPI, starlette, httpx, argon2, bcrypt, reportlab, pypdfium2 and OpenCV are installed. **No Tesseract, no TTS engine (espeak, piper), no segno or qrcode.** OpenCV can encode and decode QR codes, so a QR round trip is verifiable. No device or browser is available to me, so every phone, camera, airplane-mode and audio claim stays `DEVICE_VERIFICATION_REQUIRED`.

## Phases

| Phase | Work | Planned outcome | Known limit |
|---|---|---|---|
| 0 | Audit, baseline, preserve evidence | done (`REPOSITORY-AUDIT.md`, `BASELINE-TEST-RESULTS.md`) | |
| 1 | Product identity (alias, transfer, multi-item, confirmation), snapshot store with SHA-256 verification on read, label retrieval service with explicit states | TESTED with mocked transport and the recorded live fixture; one live PPLS call to verify the integration | live only for what EPA's public API allows |
| 2 | Word/line text-span provenance, extraction classification (`EXTRACTED`, `SUSPECTED_INCOMPLETE`, `AMBIGUOUS_LAYOUT`, `OCR_REQUIRED`, `NON_SAFETY`, `UNRESOLVED`), OCR engine interface, per-label extraction report, number/unit preservation tests | TESTED on the 20 frozen PDFs | OCR engine itself `BLOCKED` (no Tesseract); interface and detection tested |
| 3 | Translation status taxonomy and publish gate; adapters for guide-exact, official bilingual label (identity-checked), human-reviewed; package builder, validator, canonical hash; mypy-strict fixes | TESTED including negative tests | no entry is verified, so real packages carry **zero** Spanish; that is correct |
| 4 | Review service: FastAPI + SQLite, roles, translation workflow with separation of duties, guide verification, official-label association review, hash-chained audit log, evidence dashboard (machine / human / pending / excluded), CSV/JSON export, small HTML console | TESTED with synthetic users in temporary databases | statement-level annotation UI `NOT_IMPLEMENTED`: the CSV workflow remains the annotation path |
| 5 | Worker PWA: search, registration entry, identity confirmation, version selection, bilingual reading, source panel, unavailable notice, accessibility | TESTED (Node); layout `DEVICE_VERIFICATION_REQUIRED` | no visual or screen-reader testing available |
| 6 | Offline: service worker, IndexedDB store, integrity verification, stale detection, cache management; audio eligibility logic | TESTED against an in-memory store; real IndexedDB, service worker and airplane mode `DEVICE_VERIFICATION_REQUIRED`; audio assets `BLOCKED` (no engine, DEC-003 open, no reviewed audio) | |
| 7 | Employer console: lookup, reference lists, QR companion cards ("Material de apoyo"), print views | TESTED, QR decode round trip verified with OpenCV | no REI or clearance logic, by rule |
| 8 | Security: roles, argon2 hashing, sessions, validation, upload limits, headers, audit, backup and restore | TESTED (authorization and abuse cases) | no external penetration test |
| 9 | End-to-end: run the service, run the PWA tests, build packages for the 20 frozen labels, rebuild docs | `INTEGRATION_VERIFIED` only for what I actually ran | |

## Order of work
1. mypy-strict fixes in `match`/`guide` (steering standard). 2. Phase 1. 3. Phase 2. 4. Phase 3. 5. Phase 4 and 8 together (the service). 6. Phases 5, 6, 7 (PWA and employer pages). 7. Phase 9. 8. Documents, specs, steering amendment (DEC-019), final report and machine-readable status.

## Rules that do not move
No LLM or machine translation. No fuzzy automatic acceptance. Original English always kept. Unmatched stays English with the notice. No REI automation. Human fields stay pending. The G1 threshold, corpus and findings are unchanged, and no pathway's Spanish is ever counted toward the exact-guide metric.
