# Kiro configuration verification

Kiro IDE 1.5.11. Evidence from the session that wrote the configuration and the session that resumed G1 (same IDE session, no restart observed). Status words: VERIFIED (observed), NOT VERIFIED (not observed), BLOCKED (needs a human IDE action).

| # | Item | Status | Evidence |
|---|---|---|---|
| 1 | Fresh Kiro session | BLOCKED | The agent cannot restart the IDE. |
| 2 | `PostFileSave` hooks execute | NOT VERIFIED | Dozens of agent edits to files matching the hook matchers (`scripts/*.py`, `pipeline/tests/*.py`, `pipeline/ev_pipeline/match/normalize.py`) produced 0 log lines with `"stdin": true` in `docs/kiro-evidence/hook-runs.log`. Every line in that log came from a manual command-line run. |
| 3 | Log contains real invocation evidence | NOT VERIFIED | Same data. The log format records `stdin` so Kiro-delivered runs can be told apart from manual ones. |
| 4 | Real `PreTaskExec` payload captured | BLOCKED | Running a spec task is an IDE action. `docs/kiro-evidence/payloads/` does not exist. |
| 5 | Gate based on verified payload format | NOT DONE | No payload exists. The gate still guesses (task number under keys containing "task"). |
| 6 | Gate not reported as enforced when task context is unreadable | VERIFIED (by test) | `kc.g1_gate` returns `GATE_NOT_ENFORCED` and exit 0, logged as `skipped`. Covered by `test_gate_unrecognised_payload_is_reported_not_silently_passed`. This shows the script's behaviour, not that Kiro calls it. |
| 7 | Steering loads in a fresh session | NOT VERIFIED | Two fresh-context sub-agent probes reported `NONE IN CONTEXT`, before and after adding `AGENTS.md`. The agent's own system prompt contains no workspace steering. |
| 8 | Specs pane / Analyze Requirements | BLOCKED | IDE UI actions. |
| 9 | Custom agent permission rules | NOT VERIFIED | `invoke_sub_agent` returned "Agent 'epa-data-engineer' not found in registry". The project agents are not available to this session. |
| 10 | Results documented | DONE | This file. |

## Update during G1 work (same IDE session)
- `PostFileSave` still did not fire: after about 100 further agent file writes matching the hook matchers, `docs/kiro-evidence/hook-runs.log` contains only lines from manual runs (`"stdin": false`). Item 2 remains NOT VERIFIED.
- The hook scripts were run by hand as a substitute for the unverified hooks. They found real defects in the work: a Spanish-looking regex literal in `segment/sections.py` (fixed with the documented pragma and reason) and a stale guide worksheet. This shows the checks work. It does not show Kiro runs them.
- The five project agents still cannot be invoked from this session (`Agent '…' not found in registry`).

## What the human must do (about 10 minutes)
1. Close and reopen the workspace in Kiro IDE (or start a new chat session). Trust the workspace if prompted.
2. In Kiro, open the **Agent Hooks** panel and confirm the 7 hook files / 9 hooks are listed and enabled. Screenshot it into `docs/kiro-evidence/`.
3. Ask Kiro to make a trivial edit to `pipeline/ev_pipeline/match/normalize.py` (add and remove a blank line). Then check `docs/kiro-evidence/hook-runs.log` for lines with `"stdin": true`, and the Kiro output panel for hook logs.
4. In the Specs pane, open `etiqueta-viva`. Run **Analyze Requirements**. Save the findings as `docs/kiro-evidence/analyze-requirements-<date>.md`.
5. Run one spec task (for example 0.1.1) from the Specs pane. Then open `docs/kiro-evidence/payloads/gate.json`. If it does not exist, the `PreTaskExec` hook did not run; check the Agent Hooks panel and the Kiro output panel.
6. In a new chat, ask: "List the safety invariants you were given for this project, without reading files." If it quotes I1–I12, steering is loaded.
7. In the chat agent picker, check for `/epa-data-engineer` and the other four. Ask `/epa-data-engineer` to create `app/permission_probe.txt`; the deny rule should refuse it. Delete the file if it appears.
8. Send the captured `gate.json` back, and the gate will be fixed against the real format (task 0.1.6).

## Unresolved limitations
- Hook firing, steering loading, and agent permission enforcement are all unobserved. Treat them as untrusted until step 1–7 pass. The safety rules also live in `AGENTS.md`, the steering files and the task workflow, and the same invariants are checked by hook scripts that can be run by hand: `python scripts/kiro_hook.py task-complete`.
- Hook `PostFileSave` fires for agent edits only, not for manual edits (kiro.dev docs).
- Exit-code semantics for non-2 non-zero codes on pre-event hooks are documented inconsistently; no hook depends on them.
- `scripts/kiro_checks.py` structure validation is a project-written check against documented formats, not an official Kiro validator.
