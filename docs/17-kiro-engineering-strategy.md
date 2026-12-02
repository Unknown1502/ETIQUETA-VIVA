# 17 — Kiro Engineering Strategy

Related: [01 V1–V7](01-evidence-and-traceability.md) · [.kiro/](../.kiro/) · [19 write-up](19-demo-and-hackathon-submission.md) · [implementation/phase-6](../implementation/phase-6-kiro-integration.md)

All configuration formats below were checked against kiro.dev docs fetched on 2026-11-26 (V1–V7). Anything not confirmed there is marked **VERIFY**.

## 0. Honesty requirement for the write-up
This spec package was drafted **outside Kiro**, by another AI coding assistant, on 2026-11-26, and is imported into Kiro. Kiro documents this exact path as a Design-First use case: "Porting design documents from other tools into Kiro" (V2). The Kiro write-up (rules S2) must say so plainly and then show what Kiro itself did:
- requirements analysis;
- task execution;
- hooks;
- PBT;
- MCP;
- the Power;
- the Crew App, if built.

Do not present imported documents as Kiro-generated (DEC-018).

## 1. Capability map
| ID | Capability | Artifact (path) | Used for | Evidence that it was really used |
|---|---|---|---|---|
| KIRO-001 | Feature spec (Design-First) | `.kiro/specs/etiqueta-viva/{requirements,design,tasks}.md` | Single source for implementation order; EARS acceptance criteria | Kiro **Analyze Requirements** run on import, with findings committed as `docs/kiro-evidence/analyze-requirements-<date>.md`; task checkboxes advanced by Kiro task execution in git history |
| KIRO-001b | Bugfix specs | `.kiro/specs/<bug-name>/bugfix.md` (+ design/tasks) | Every critical error or G1 failure class becomes a bugfix spec (current/expected/unchanged behaviour) | ≥ 1 bugfix spec created from a real G1 finding |
| KIRO-002 | Steering | `.kiro/steering/*.md` (front matter per V1) | Product context, architecture, safety rules always on; coding/testing rules on matching files | Steering files in the repo; write-up quotes one instance where steering changed Kiro's output, with a before/after diff |
| KIRO-003 | Hooks | `.kiro/hooks/*.json` (schema v1, V4) | Automatic tests on save, gate enforcement before tasks, provenance check, stop-time safety review | Hook command scripts append to `docs/kiro-evidence/hook-runs.log` (timestamp, hook name, exit code). The log is committed |
| KIRO-004 | Property-based testing (Kiro Correctness, **IDE only**, V3) | `design.md` "Correctness Properties" + `pipeline/tests/properties/` | The safety invariants of [10 §7](10-spanish-matching-engine.md) | Hypothesis tests reference property IDs; shrunk counterexamples saved under `pipeline/tests/regressions/`; screenshot of the Kiro property panel |
| KIRO-005 | MCP | `.kiro/settings/mcp.json` (V5); servers in `mcp/` | PPLS lookups and guide search while annotating G1 and writing tests | Transcript excerpts in `docs/kiro-evidence/mcp-sessions.md` |
| KIRO-006 | Power | `power/etiqueta-viva-labels/` (`plugin.json`, `skills/`, `mcp.json`; V6) | Reusable "verify Spanish label statements against the EPA guide" capability for other projects | Installed from the GitHub URL into a clean Kiro workspace; screenshot plus a short note |
| KIRO-007 | Crew App (**stretch**) | separate public repo `etiqueta-viva-crew` (bonus-prize rule S2: separate repo, same GitHub account) | Employer helper: list of farm products, weekly **data-freshness** check of saved products against PPLS, preparation of preload lists. **No REI or re-entry logic** (Rule G) | Repo + `app.json` + a Crew dashboard screenshot; only if Phases 0–4 are complete |
| KIRO-008 | Kiro write-up | Devpost form + `docs/kiro-writeup.md` | Required submission item (S2) | — |

## 2. Specs
- **Import path:** open the workspace in Kiro IDE → Specs pane shows `etiqueta-viva` → run **Analyze Requirements** → resolve findings by editing `requirements.md` (each change references a DEC entry if it changes scope).
- Task execution: run tasks one at a time in Phase 0. Parallel waves are allowed only for tasks marked independent in `tasks.md` (Kiro builds the dependency graph, V2).
- Bugfix specs: G1 failure classes (segmentation misses, guard false rejections) each get a bugfix spec. A fix must not change accepted-match behaviour on other gold statements ("unchanged behaviour" section).

## 3. Steering (created in this package)
| File | Inclusion | Why |
|---|---|---|
| `product-context.md` | `always` | Who, what, the limits, the gates |
| `architecture.md` | `always` | Prevents the agent from inventing servers, LLM calls, or new stacks |
| `safety-and-content-rules.md` | `always` | Rules A–G; the forbidden list; fail-closed |
| `coding-and-testing-standards.md` | `fileMatch` on `pipeline/**/*.py`, `app/src/**/*.ts`, `app/src/**/*.tsx`, `mcp/**/*.py`, `benchmark/**/*.py` | Loaded only when touching code |

## 4. Hooks (schema per V4; created by tasks 0.1.5 test-on-save, 0.1.6 gate, 6.1 provenance + Stop review, 6.2 G1 regression)
Hook files are **not** created now, because the commands they call do not exist yet. A file-save hook would fail on every save. Exact contents to create:

`.kiro/hooks/matcher-tests-on-save.json`
```json
{
  "version": "v1",
  "hooks": [{
    "name": "matcher-tests-on-save",
    "description": "Run normalization/matcher/guide unit+property tests when engine code changes",
    "trigger": "PostFileSave",
    "matcher": "pipeline[\\\\/]ev_pipeline[\\\\/](match|guide|segment|package)[\\\\/].*\\.py$",
    "action": { "type": "command", "command": "python scripts/kiro_hook.py tests-engine" },
    "timeout": 300
  }]
}
```
`.kiro/hooks/provenance-check-on-save.json`: `PostFileSave` on `^(app[\\\\/]src|data[\\\\/]products)[\\\\/].*\\.(ts|tsx|json)$` → `python scripts/kiro_hook.py provenance`. This fails, and reports to the agent, if any Spanish-looking string literal in `app/src` is not an allow-listed UI string, or if any package `esText` is not in the verified corpus.

`.kiro/hooks/g1-regression-after-task.json`: `PostTaskExec` → `python scripts/kiro_hook.py g1-regression` (timeout 900). It runs REG-CORPUS when gold exists; otherwise it prints "G1 gold not available" and exits 0.

`.kiro/hooks/gate-before-task.json`: `PreTaskExec` → `python scripts/kiro_hook.py gate`. Exit code **2 blocks** the task (V4). The script blocks any task numbered ≥ 1.x (Phases 1–6) unless `benchmark/g1/results/g1-results.json` has `"decision": "PASS"`.
- **VERIFY:** the STDIN JSON payload for `PreTaskExec` (task identifier field name) is not documented in the pages read.
- Task 0.1.6 must first log the payload to `docs/kiro-evidence/pretask-payload.json`, and only then implement matching on it.

`.kiro/hooks/safety-review-on-stop.json`: `Stop` → `{"type":"agent","prompt":"Before finishing: list every file you changed under app/src, data/, pipeline/ev_pipeline/match and pipeline/ev_pipeline/guide. Confirm you did not write any Spanish safety text by hand, did not add fuzzy matching, and did not add REI timing. If any of these happened, revert them and explain."}`.

`scripts/kiro_hook.py` is a single dispatcher. It reads the STDIN JSON, appends `{ts, hook, exit}` to `docs/kiro-evidence/hook-runs.log`, and exits with the underlying status.

## 5. Property-based testing
- `design.md` lists properties P1–P12 in Kiro's format ("*For any* … **Validates: Requirements X.Y**") so the Correctness feature can link them (V3).
- Implementation: Hypothesis in `pipeline/tests/properties/test_*.py`, with `@settings(max_examples=500, derandomize=False)` locally and `max_examples=2000` nightly. fast-check for app-side PBT-RENDER-01.
- Counterexample reporting: Hypothesis prints the shrunk example. The developer adds it with `@example(...)` and copies it to `pipeline/tests/regressions/README.md` with a date and requirement ID.

## 6. MCP (`.kiro/settings/mcp.json`, created in task 6.3)
```json
{
  "mcpServers": {
    "ev-ppls":  { "command": "python", "args": ["-m", "ev_mcp.ppls_server"],  "env": {} },
    "ev-guide": { "command": "python", "args": ["-m", "ev_mcp.guide_server"], "env": { "EV_GUIDE_DIR": "data/guide/STGPL-2e-2024-12" } }
  }
}
```
Tools per [12 §5](12-api-contracts.md). `ev-guide` serves only VERIFIED entries plus statuses.

## 7. Power (task 6.4)
`power/etiqueta-viva-labels/plugin.json`: keywords such as "pesticide label", "EPA Reg. No.", "Spanish Translation Guide", "PRIA 5". **VERIFY** the exact `plugin.json` field names against kiro.dev/docs/powers/create.md / agent-plugins.org before writing; V6 confirms only the file's role.
- `skills/verify-label-spanish/SKILL.md`: how to fetch a label via PPLS, segment it, run `match_dry_run`, and never author Spanish.
- `mcp.json` reuses the two servers.

## 8. Crew App (stretch, task 6.7; only after GATE-002)
Minimal **agent-only** app (V7 example shape):
```json
{ "name": "etiqueta-viva-crew", "skills": ["skills/label-freshness"], "minKiroCrewVersion": "VERIFY" }
```
Scheduled job: weekly, run `ev refresh` logic against the employer's product list and post "N productos tienen una etiqueta más nueva en la EPA" to the chosen channel. Cron declaration format: **VERIFY** in kiro.dev/docs/crew/apps/manifest.md. Explicitly excluded: any message about re-entry, REI, or when it is safe to enter.

## 9. What not to do with Kiro
- No Kiro-generated Spanish.
- No vibe-coded changes to `ev_pipeline.match` without a spec task and passing hooks.
- Never git-ignore `.kiro/` (rules S2 disqualification risk).
