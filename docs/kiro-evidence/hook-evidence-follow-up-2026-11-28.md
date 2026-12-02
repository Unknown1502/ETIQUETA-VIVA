# Hook evidence follow-up (2026-11-28)

This note follows up `configuration-verification.md` (2026-11-26). That file is kept unchanged as the record of what was observed then. `hook-runs.log` and `payloads/` are not edited by this note.

## What the 2026-11-26 record says (still true for that date)

- `PostFileSave` hooks had not fired: dozens, later about 100, agent edits to files matching the hook matchers produced no log line with `"stdin": true`.
- No `PreTaskExec` payload had been captured, and `payloads/` did not exist.
- Steering loading in a fresh session was NOT VERIFIED (two fresh-context probes reported none in context).
- The five project agents could not be invoked ("not found in registry").

## What the later log establishes

Counts are from `hook-runs.log` as of 2026-11-28 11:17:36 UTC (564 entries).

`scripts/kiro_hook.py` records `"stdin": true` when it receives an event payload on standard input, and `false` for a command-line run with no payload.

| Hook name in the log | Hook definition (`.kiro/hooks/`) | `stdin: true` runs | Result |
|---|---|---:|---|
| `spanish-literal-guard` | `spanish-literal-guard-on-save` (PostFileSave) | 423 | all pass |
| `tests-engine` | `engine-tests-on-save` (PostFileSave), original mode that ran engine tests, 2026-11-27 09:47–13:41 UTC | 49 | 35 fail, 14 pass |
| `tests-on-save` | the same `engine-tests-on-save` hook after the M1 change to collection only | 40 | all pass |
| `stop-safety-scan` | `stop-safety-scan` (Stop) | 12 | all pass |
| **Total** | | **524** | first 2026-11-27 08:49:36 UTC, latest 2026-11-28 11:17:36 UTC |

The other 40 entries have `"stdin": false`. They are command-line runs made by hand (35 before N5, and 5 during the N5 checks at 11:14 UTC, described below).

The four files in `payloads/`, written on 2026-11-27, are copies of received payloads. Each contains:

- `hook_event_name`: `PostFileSave` for `spanish-guard`, `tests-engine` and `tests-on-save`, and `Stop` for `stop-scan`;
- the workspace `cwd`;
- `session_id` `sess_0c31959a-5ecc-4da2-b0c5-4d3decd0981a`;
- for `PostFileSave`, the saved file's path.

**Conclusion:** from 2026-11-27 onward, Kiro IDE delivered `PostFileSave` and `Stop` events to these hooks in that agent session. The 2026-11-26 finding and this one are both accurate for their dates.

**Limit:** `"stdin": true` shows only that a payload arrived on standard input. The conclusion that Kiro sent it rests on the payload files, which name Kiro hook events and the session. No manual run with a piped payload is known.

## What remains unverified

- **Task hooks** (`g1-gate-before-task` on `PreTaskExec`; `task-completion-checks` and `g1-regression-after-task` on `PostTaskExec`): no Kiro-delivered run is recorded and no task payload was captured. No spec task was run from the Specs pane.
- **Other save hooks:** `negation-safety-on-save`, `guide-provenance-on-save` and `g1-results-integrity-on-save` have no Kiro-delivered run in the log.
- **Why hooks did not fire before 2026-11-27:** not established. No restart or reconfiguration is recorded in the repository.
- **Steering loading:** not re-verified by a repository record. The N1–N5 agent session received the steering files as workspace rules, but that is a session observation and not logged.
- **Custom agents:** not invoked. There is no evidence that their permission rules are enforced.
- **Agent Hooks panel screenshot:** step 2 of the human checklist in `configuration-verification.md` has not been done.

## Manual runs added during N5

On 2026-11-28 at 11:14:52–53 UTC the N5 verification ran `scripts/kiro_hook.py` by hand for `spanish-guard`, `stop-scan`, `config`, `provenance` and `results-integrity`. That appended 5 entries with `"stdin": false`, all pass. After the N5 reconciliation instruction ("do not change historical evidence logs"), checks call the functions in `scripts/kiro_checks.py` directly, which write nothing to the log.

Kiro keeps appending `Stop` hook entries at the end of agent turns, so the log is a live file. The counts above are dated for that reason.
