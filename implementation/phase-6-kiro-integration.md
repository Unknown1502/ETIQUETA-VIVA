# Phase 6: Kiro Integration, CI, Deployment and Submission

**Objective:** make the Kiro engineering visible and verifiable; ship a reliable public build; submit on time.
**Spec tasks:** 6.1–6.8 (hooks from tasks 0.1.5–0.1.6 already exist) · **Docs:** [17](../docs/17-kiro-engineering-strategy.md), [18](../docs/18-deployment-and-operations.md), [19](../docs/19-demo-and-hackathon-submission.md)

## Entry criteria
- Phase 4 exit (Phase 5 optional).
- Hook evidence log already accumulating since Phase 0.

## Steps
| Task | What | Evidence produced |
|---|---|---|
| 6.1 | Provenance `PostFileSave` hook + `Stop` safety-review agent hook | `hook-runs.log` lines; one example where the hook caught a problem (if it happened; do not stage fake failures) |
| 6.2 | G1 regression `PostTaskExec` hook | log lines after task runs |
| 6.3 | MCP servers + `.kiro/settings/mcp.json` | `docs/kiro-evidence/mcp-sessions.md` |
| 6.4 | Power (verify `plugin.json` fields first) | install screenshot in a clean workspace |
| 6.5 | CI workflows | green runs linked in README |
| 6.6 | Deploy (DEC-011), E2E-NET against the deployed URL | URL in README + Devpost |
| 6.7 | Crew App (stretch; separate repo; no REI) | repo + dashboard screenshot |
| 6.8 | Kiro write-up, video, submission | Devpost submission confirmation |

## Kiro write-up outline (`docs/kiro-writeup.md`)
1. Honesty note: the spec was drafted outside Kiro and imported Design-First (DEC-018).
2. What **Analyze Requirements** found, and what changed as a result.
3. Spec-driven execution: task history, and the bugfix specs born from G1.
4. Steering: one concrete before/after.
5. Hooks: what they run, real log excerpts, and the gate hook.
6. PBT: properties P1–P13, the counterexamples found, and the fixes.
7. MCP and the Power: how they were used during annotation and testing.
8. Crew App, if built.

## Submission-day checklist
Re-read the official rules page; then work through the [19 §1](../docs/19-demo-and-hackathon-submission.md) table:
- `.kiro/` committed and not ignored;
- licence visible in the GitHub About section;
- video public and under 3 minutes;
- app URL works in a private window with no login;
- submit well before **2026-12-04 2:00 PM PT**.
