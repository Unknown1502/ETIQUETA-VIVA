---
inclusion: always
---
# Implementation workflow

## Before starting any task
1. Read the task in `.kiro/specs/etiqueta-viva/tasks.md`: its requirements, dependencies, tests, completion condition and capability gate.
2. Confirm every listed dependency is done. If a dependency is open, stop and say which.
3. Apply capability-specific gates from ADR-001. G1 being INCOMPLETE does not block independent EPA ingestion, identity, PDF provenance, English-only UI, review infrastructure, employer tooling or tests. It **does** block worker publication of Guide-derived Spanish, Guide-matching release claims and any G1 PASS claim. Official-label and human-reviewed content follow their separate human approval gates in ADR-002.
4. Check `benchmark/g1/results/g1-results.json` before any Guide matching/publication task. If the decision is not PASS, keep Guide output reviewer-only/unavailable. If it is NO_GO, stop the Guide capability and report NO-GO without lowering the threshold.
5. If the task is marked **[HUMAN]**, do not complete it. Prepare tooling or templates and state what the human must do.

## While working
- One task at a time. Small diffs. No unrequested refactors or features.
- Keep the existing code style and the module boundaries in `architecture.md`.
- Never edit files you did not create or were not asked to touch without saying so. Do not overwrite user work; copy first when in doubt.
- Spanish safety text is never authored. If a test needs Spanish, load it from the verified guide corpus.

## Finishing a task
- Run the tests the task lists. Read their exit status. Report the real result, including failures.
- The hooks `task-completion-checks` and `g1-regression-after-task` run after a task. Treat their output as part of the result. Do not hide a failing hook.
- Update the task checkbox only when its completion condition is met by evidence you can point to (command, exit code, file).
- Report: files changed, commands run, test results, remaining blockers. Mark manual verification as PENDING, never as done.

## Failure handling
- When a safety check fails, fix the cause. Do not weaken the check, widen a threshold, or edit gold or corpus data to make it pass.
- Critical errors found in G1 become a bugfix spec (`.kiro/specs/<bug-name>/bugfix.md`) with an "Unchanged Behavior" section.
- If you are unsure whether something is allowed by the safety rules, treat it as not allowed and ask.
