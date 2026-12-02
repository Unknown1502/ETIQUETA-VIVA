---
inclusion: fileMatch
fileMatchPattern: ["pipeline/**/*.py", "benchmark/**/*.py", "mcp/**/*.py", "scripts/**/*.py", "app/src/**/*.ts", "app/src/**/*.tsx", "schemas/**/*.json"]
---
# Coding and testing standards

## Python (pipeline, benchmark, mcp, scripts)
- Python 3.11. `ruff` for format/lint. `mypy --strict` for `ev_pipeline/match`, `ev_pipeline/guide`, `ev_pipeline/package`.
- Pydantic v2 models mirror `schemas/*.v1.json`; a schema test asserts parity.
- `pdfplumber` for PDFs (not PyMuPDF, DEC-016). `httpx` for HTTP, only through `ev_pipeline.ppls`: timeouts, 3 retries (2/4/8 s) on 429/5xx/timeout, never on 404, ≤ 1 request/s.
- No `print` in library code; use `logging`. CLI exit codes per `docs/12` §2 (0 ok, 2 usage, 3 network, 4 schema drift, 5 parse, 6 safety validator, 7 gate failed).
- Determinism: sort before iterating dicts or sets for output. No unseeded `random`. No wall-clock time in `match`/`guide`.
- A Spanish-looking string literal in Python needs a `# ev-allow-spanish: <reason>` pragma, and the reason must not be "safety text". The hook `spanish-literal-guard` enforces this.

## TypeScript (app)
- `strict: true`, no `any`. Preact functional components. Text via JSX text nodes only; never `dangerouslySetInnerHTML` or `innerHTML`.
- UI strings in `app/src/i18n/es.json` / `en.json`. Safety content comes only from packages. Storage via `idb`. Every package read goes through `PackageStore` + `RenderGuard` (`docs/12` §4). `lang="es"` / `lang="en"` on content nodes.

## Tests
- A task is not done until the tests it lists exist and pass locally.
- Unit: `pytest` / `vitest`. Property: `hypothesis` / `fast-check`. Name property tests by ID: `test_PBT_MATCH_02_negation_mutation_never_matches`. The docstring cites requirement IDs.
- Hypothesis counterexamples become `@example(...)` and a row in `pipeline/tests/regressions/README.md` (date, property ID, input, fix).
- Expected Spanish in tests is loaded from the verified corpus, never typed.
- Tests that verify negation behaviour carry `@pytest.mark.negation`. The `negation-safety-on-save` hook runs only those and fails if none exist.
- Matcher changes need: negation mutation test, number mutation test, no-substring test, determinism test, provenance test (`docs/15` PBT-MATCH-01..05).
- G1 corpus and gold under `benchmark/g1/` are frozen after first results. Do not edit them to make tests pass (`docs/16` §8).
- Before finishing an engine change run `python -m pytest pipeline/tests -q`. After gold exists, run `ev bench g1 --regression`.
- Never report a test as passing unless you ran it and read its exit status.

## Commits
One task per commit. Prefix `[task X.Y]` plus requirement IDs. Never commit `.env*`, credentials, or PNASH translation content (DEC-012). Never add `.kiro/` to `.gitignore`.
