# Repository audit (Phase 0)

Scope: everything under the workspace root. Method: directory inventory, reading the specs and steering, running the baseline (see `BASELINE-TEST-RESULTS.md`).

## Inventory

| Area | Contents | Size | Status |
|---|---|---|---|
| `pipeline/ev_pipeline` | 24 files, ~1,920 lines: `ppls` (client, schema), `labels` (download), `pdf` (extract, classify), `segment` (sections, statements), `guide` (ingest, build, verify, review_csv), `match` (normalize, index, engine), `run`, `cli`, `util` | small | **Working and tested**; see gaps below |
| `pipeline/tests` | 17 files, ~2,730 lines, 311 passing | | Keep every test |
| `benchmark/g1` | corpus (20 frozen PDFs, FROZEN.json), annotation tooling, validate, run, audit, pilot, 3,140 lines | 18.7 MB | **Frozen evidence. Do not modify.** `slice/` is a leftover development run |
| `data/guide/STGPL-2e-2024-12` | source PDF, 264 extracted entries (all NEEDS_MANUAL), CSV sheets, ingest report | 1.2 MB | Human-owned decisions live in `verification.json` (empty) |
| `reports/g1` | FINAL-G1-* and pilot reports | | Generated; authoritative findings |
| `.kiro` | 6 steering, 7 hooks, 5 agents, 1 spec (3 files) | | Written; **not verified to load in the IDE** (see `docs/kiro-evidence/configuration-verification.md`) |
| `docs` | 21 engineering documents | 156 KB | Architecture of record: static PWA, build-time pipeline, no runtime server |
| `reference/opus-kiro-config-original` | original draft `.kiro` | | Backup; keep |
| `scripts` | hook dispatcher and checks, exploration helpers | | Keep |
| `app/`, `mcp/`, `power/`, `schemas/`, `snapshot/` | **do not exist** | | Nothing to preserve |

## What works (preserve, extend, do not rewrite)
- PPLS client: rate limit, retries incl. truncated bodies, no retry on 404, URL only from validated `pdffile`. Live fixture recorded.
- PDF extraction with per-page word boxes, adaptive x-tolerance, column detection; page classification; section and statement segmentation with route and list-header links; page furniture listed, not merged.
- Normalization, exact/span matcher with guards (negation, number, unit, route, ambiguity), audit records; corpus-wide negation, number and substring mutation tests on the real guide.
- Guide ingestion with positional pairing and flags; verification persistence that survives rebuilds only while text is unchanged.
- G1 annotation workflow, validation, agreement metrics, audit, pilot. All human fields genuinely empty.

## Gaps and unsafe assumptions
| # | Finding | Severity | Plan |
|---|---|---|---|
| 1 | `mypy --strict` fails on `match` and `guide` (4 errors); steering demands clean | medium | fix in Phase 3 start |
| 2 | Statement provenance is page plus a union bbox plus an op list. No word or character span, so a reviewer cannot point at the exact source text | **high** (directive requires text-span provenance) | add word/line spans in Phase 2 |
| 3 | Segmenter has no section-end detection on booklets; text after a section is swept in (seen: marketing and "[Deleted]" fragments inside FIRST_AID) | high for denominators, safe for matching | add explicit classification `NON_SAFETY_TEXT` / `AMBIGUOUS_LAYOUT`; do not hide |
| 4 | No OCR path. A page with no text layer is classified `NO_TEXT_LAYER` and dropped. No Tesseract on this machine | high | implement `OCR_REQUIRED` status and an engine interface; engine itself BLOCKED here |
| 5 | Only one Spanish source exists (verified guide exact match). No official-label or human-reviewed pathway, no status taxonomy beyond `MATCHED_*` | high | Phase 3 |
| 6 | Steering invariant I2 allows only guide-verified Spanish. The directive adds two governed human pathways | **policy conflict** | record DEC-019, amend I2 narrowly, keep I1 (no machine translation) |
| 7 | No package builder, catalog, schemas, snapshot store, product-identity resolution (alias, transfer, multi-item) | high | Phase 1, 3 |
| 8 | No reviewer service, no authentication, no audit log, no roles | high | Phase 4, 8 |
| 9 | No worker or employer application | high | Phases 5-7 |
| 10 | Hooks and agents unverified in the IDE; project agents not in this session's registry | known | state as unverified; do not claim active |
| 11 | No `.gitignore`; not a git repository; `.hypothesis/` and `err.txt` at the root (both scratch) | low | add `.gitignore`; propose removing `err.txt` (my own failed command output) |
| 12 | 148 ruff findings | low | auto-fix the safe ones, inspect the 8 loop-variable closures |

## Decisions recorded for this implementation
1. **Architecture.** The worker PWA stays a static, offline-first app with no runtime server and no LLM, as in `docs/07`. Roles, authentication, review workflow and audit need a server, so they live in a separate, internal **review service** (Python, FastAPI + SQLite) that the worker app never calls. The service publishes approved packages as static files. This extends `docs/07`; recorded as DEC-019.
2. **No build-step front end.** `npm install` of a Vite/Preact toolchain cannot be relied on here. The PWA is plain ES modules tested with `node --test`. This deviates from the "Vite + TypeScript + Preact" line in steering and is recorded in the same DEC. Types are documented with JSDoc and checked by tests, not by `tsc`.
3. **Safety invariants.** I1 (no LLM or machine translation of safety text) is unchanged. I2 is amended narrowly to the three governed pathways in the directive, each of which requires a human or an official source. Nothing becomes publishable without its gate.
4. **Evidence.** Frozen corpus, pilot reports and G1 files are read-only inputs. The new work reads them and never rewrites them.
