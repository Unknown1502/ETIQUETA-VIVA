# Repository map

Captured: 2026-11-27. Machine-readable counts: `reports/implementation/repository-inventory.json`.

## Product code

| Path | Responsibility | Current state |
|---|---|---|
| `pipeline/ev_pipeline/ppls/` | EPA PPLS client, schema validation and registration identity | IMPLEMENTED, TESTED; one recorded real response and one later live integration check exist |
| `pipeline/ev_pipeline/labels/` | Label URL construction, PDF download checks and label service | IMPLEMENTED, TESTED |
| `pipeline/ev_pipeline/snapshot/` | Immutable content-addressed snapshots and hash-chain index | IMPLEMENTED, TESTED |
| `pipeline/ev_pipeline/pdf/`, `segment/`, `extract/` | PDF words/lines, page classes, text-layer checks, sections, statements, provenance and extraction reports | IMPLEMENTED, TESTED; OCR engine unavailable |
| `pipeline/ev_pipeline/guide/`, `match/` | Guide ingestion, human verification records and deterministic exact matching | IMPLEMENTED, TESTED; 0 Guide entries are human-verified |
| `pipeline/ev_pipeline/translate/` | Source-specific records, Guide adapter, official-label pairing, human review, merge and package validation | IMPLEMENTED, TESTED; policy reconciliation pending at baseline |
| `pipeline/ev_pipeline/employer/`, `site.py` | QR companion cards and static-site assembly | IMPLEMENTED, TESTED |
| `pipeline/ev_service/` | Internal FastAPI/SQLite review and publication service | IMPLEMENTED, TESTED with temporary databases; not deployed |
| `app/` | Plain-ES-module worker shell, service worker, storage, identity and reader | TESTED as modules; **does not satisfy mandatory frontend standard** |
| `pipeline/tests/` | 31 Python source test files plus fixtures | 722 passed, 1 skipped at baseline |
| `app/tests/` | Node tests and synthetic packages | 67 passed at baseline |

## Evidence and governed data

| Path | Contents | Rule |
|---|---|---|
| `benchmark/g1/corpus/` | Frozen 20-label corpus and provenance | Read-only; do not edit to affect results |
| `benchmark/g1/results/` | G1 result (`INCOMPLETE`) | Historical and current gate evidence |
| `benchmark/g1/annotation/`, `gold/`, `audit/` | Human workflows | Empty/PENDING; agents must not fabricate them |
| `data/guide/STGPL-2e-2024-12/` | Pinned Guide source, 264 extracted entries and verification trail | Entries start NEEDS_MANUAL; humans alone verify |
| `reports/g1/` | G1 and pilot reports | Keep measured results separate from diagnostics |
| `reports/implementation/` | Implementation evidence and final deliverables | In progress |
| `reference/` | Original Kiro configuration and preserved references | Do not overwrite |

## Kiro configuration

| Path | Contents | Evidence state |
|---|---|---|
| `.kiro/steering/` | Six steering files | Files validate; actual IDE loading remains unverified |
| `.kiro/hooks/` | Seven deterministic hook definitions | Commands pass manually; Kiro-delivered hook evidence is still incomplete |
| `.kiro/agents/` | EPA, PDF, matching, PWA and safety agents | Files exist; registry behaviour needs IDE evidence |
| `.kiro/specs/etiqueta-viva/` | Requirements, design and tasks | Needs capability-gate and multi-source revisions |
| `docs/kiro-evidence/` | Hook and configuration evidence | Must distinguish manual execution from Kiro execution |

## Missing or inconsistent areas

- `schemas/` does not exist although steering requires versioned schemas.
- No root `.git` repository exists.
- No root `.gitignore` exists.
- The README describes implementation as not started and is stale.
- The current app has no `package.json`, Vite build, TypeScript config, Preact components, `idb` dependency or JSON localization files.
- No real-device matrix, audio approvals, native Spanish UI review or user-organisation validation exists.
- No deployment has been performed.
