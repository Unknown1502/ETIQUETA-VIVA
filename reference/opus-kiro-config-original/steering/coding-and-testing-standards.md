---
inclusion: fileMatch
fileMatchPattern: ["pipeline/**/*.py", "benchmark/**/*.py", "mcp/**/*.py", "scripts/**/*.py", "app/src/**/*.ts", "app/src/**/*.tsx", "schemas/**/*.json"]
---

# Coding and testing standards

## Python (pipeline, benchmark, mcp, scripts)
- Python 3.11. Format and lint with `ruff`. `mypy --strict` for `ev_pipeline/match`, `ev_pipeline/guide`, `ev_pipeline/package`.
- Data models: pydantic v2, mirroring `schemas/*.v1.json`. A schema test asserts parity.
- Library choices: `pdfplumber` for PDF (not PyMuPDF, licence reasons, DEC-016) and `httpx` for HTTP. HTTP goes through the `ev_pipeline.ppls` session only: timeouts and retries per docs/08 §5, ≤ 1 request/s.
- No `print` in library code; use `logging`. CLI exit codes per docs/12 §2.
- Determinism: never iterate over sets or dicts for output order without sorting. No `random` without an explicit seed. No wall-clock time inside `match`/`guide`.

## TypeScript (app)
- `strict: true`, no `any`. Preact functional components. Render text with JSX text nodes only; **never** `dangerouslySetInnerHTML`.
- UI strings live in `app/src/i18n/es.json` / `en.json`. Safety content comes only from packages.
- Storage via `idb`. Every package read goes through `PackageStore` + `RenderGuard` (docs/12 §4).
- Add `lang="es"` / `lang="en"` on content nodes.

## Tests (required for every task)
- Every task in `.kiro/specs/etiqueta-viva/tasks.md` lists its tests. A task is not done until those tests exist and pass locally.
- Unit tests: `pytest` / `vitest`. Property tests: `hypothesis` / `fast-check`. Name a property test after its ID, e.g. `test_PBT_MATCH_02_negation_mutation_never_matches`. Docstring cites the requirement IDs.
- When Hypothesis finds a counterexample, add it as an `@example(...)` and record it in `pipeline/tests/regressions/README.md` (date, property ID, input, fix commit).
- Spanish expected values in tests are **loaded from the verified guide corpus** (steering rule A). Never type them as literals.
- G1 corpus and gold files under `benchmark/g1/` are frozen after the first results. Do not edit them to make tests pass (docs/16 §8).
- Run before finishing any engine change: `python -m pytest pipeline/tests -q` and, once gold exists, `ev bench g1 --regression`.

## Commits
Small, one task per commit where possible. Message prefix `[task X.Y]` plus requirement IDs. Never commit `.env*`, credentials, or PNASH translation content. Never add `.kiro/` to `.gitignore`.
