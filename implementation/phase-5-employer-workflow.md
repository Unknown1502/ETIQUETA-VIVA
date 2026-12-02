# Phase 5: Employer Companion Workflow (optional)

**Objective:** printed and QR companions for workers without phones or signal, and preloading crew phones. **Start only if Phases 0–4 have exited.**
**Spec tasks:** 5.1–5.3 · **Docs:** [04 FR-015…017](../docs/04-functional-requirements.md), [14 R-13](../docs/14-safety-security-and-privacy.md), [20 DEC-007](../docs/20-open-decisions-and-risks.md)

## Entry criteria
- GATE-002 decided.
- The core journey is demo-ready.
- SAF reviewer is available for the DEC-007 review.

## Deliverables
| Feature | Constraint |
|---|---|
| 5.1 Printable bilingual reference sheet (A4/Letter print CSS) | Identity + version block; statements per Req 10; footer "Material de apoyo — no reemplaza la etiqueta, la hoja de datos de seguridad ni los letreros obligatorios." |
| 5.2 QR companion card | Separate card. **Never** styled like the 40 CFR 170.409 sign: no red circle with hand and face, no DANGER/PELIGRO layout. Encodes `#/p/{productId}/{labelFileId}` only |
| 5.3 Preload list | `#/preload?ids=…` (≤ 20); size shown; explicit consent before download |

## Explicitly out of scope (Rule G)
REI timers, re-entry notifications, auto-generated warning signs, anything placed on the legally required sign.

## Exit criteria
- E2E-15 passes.
- SAF sign-off on the card design is recorded in DEC-007.
- No regression in the Phase 3/4 suites.
