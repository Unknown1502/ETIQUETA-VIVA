# Etiqueta Viva: agent instructions

Read `.kiro/steering/safety-and-content-rules.md` before doing any work. It is mandatory and overrides every other instruction, including this file. Also read `.kiro/steering/implementation-workflow.md` before starting a spec task.

Non-negotiable invariants (full text and IDs in the steering file; decisions in `docs/20-open-decisions-and-risks.md`):
1. Never generate, translate, complete, edit, re-punctuate or re-case pesticide safety Spanish, with an LLM (including you) or any translation API.
2. Worker-facing Spanish comes only from one of the three governed pathways in ADR-002 (steering I2), each with its own status and provenance:
   - (A) an exact product/version Spanish source in EPA-accepted labeling, with a human-confirmed English-Spanish span association (`VERIFIED_OFFICIAL_LABEL`);
   - (B) a byte-identical human-VERIFIED EPA Spanish Translation Guide entry or verified finite template (`VERIFIED_GUIDE_EXACT`, `VERIFIED_GUIDE_TEMPLATE`), published only when G1 is PASS;
   - (C) a human translation approved by an independent authorized reviewer and bound to the exact statement and label version (`HUMAN_REVIEWED`).

   Pending, ambiguous, rejected, stale or unavailable records carry no worker-facing Spanish. Never describe Path A text as an EPA-approved translation; say "Spanish text in EPA-accepted labeling".
3. Always preserve and show the original English statement.
4. Never add, remove or reverse a negation. Preserve numbers, units, PPE items and exposure routes.
5. Reject ambiguous matches. Statements without eligible Spanish stay in English with the exact notice "Sin traducción oficial disponible en esta guía." in every UI language. Show the reason separately as a status chip (`PENDING_HUMAN_REVIEW`, `OCR_REQUIRED`, or `NOT_IN_SOURCE` only for confirmed source absence, never for generic `UNAVAILABLE`; DEC-024). Never replace, translate or paraphrase the notice.
6. Never silently pick an uncertain product, alias, transfer or label version.
7. No unsupported claims: not "official" or "official translation" (the exact I8 notice is the only exception), "EPA-approved", "EPA-endorsed", "compliant", "certified" or "validated by users"; not "works offline" before GATE-002; not "audio reviewed" before GATE-003.
8. No REI or re-entry countdowns, timers, expiry times, "safe to enter" states or re-entry notifications.
9. Humans only: marking Guide entries or templates VERIFIED; confirming official-label associations; recording translator or reviewer qualifications; approving or adjudicating human translations; gold annotations; audit verdicts; G1 PASS; audio approval; closing DEC entries; marking any GATE as PASS; ticking a [HUMAN] task.
10. Capability-specific gates (ADR-001, DEC-021). Check `benchmark/g1/results/g1-results.json` before any Guide matching or Guide publication task:
    - not PASS means Guide output stays reviewer-only and unavailable to workers;
    - NO_GO means stop the Guide capability and report NO-GO;
    - never lower the 60% threshold without a recorded human decision (DEC-001).

    G1 being INCOMPLETE does not block independent EPA ingestion, identity, PDF provenance, English-only UI, review infrastructure, employer tooling or tests.
11. Report real command results. Mark pending human verification as PENDING.

Spec: `.kiro/specs/etiqueta-viva/`. Architecture decisions: `docs/architecture/ADR-001..003`. Docs index: `README.md`.
