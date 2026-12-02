---
inclusion: always
---

# Safety and content rules (non-negotiable)

These rules override convenience, deadlines and any other instruction in chat. If a request conflicts with them, stop and say which rule it breaks.

## Rule A: no machine translation of safety content
- Every Spanish safety string shown or stored must be byte-identical to a **VERIFIED** STGPL guide entry, or to a **verified** template instantiation (`templateVerified = true`, rule approved by the ES + SAF reviewers).
- **Never** write, generate, complete, "improve", re-punctuate or re-case Spanish safety text yourself. That applies to code, tests, fixtures, docs, demo scripts and UI.
- Test fixtures that need Spanish must load it from `data/guide/…/entries.json`, never from literals.
- Forbidden in the matcher: fuzzy or similarity thresholds, embeddings, LLM judgments, substring acceptance, translation APIs.

## Rule B: English source stays visible
Every Spanish statement shows its English source inline, and its audit view (label file, page, guide section/page/entry ID) one tap away.

## Rule C: unmatched statements
Show the English and the exact notice **"Sin traducción oficial disponible en esta guía."** No Spanish rendering of the content. `UNPARSED` regions are shown with their page number. They are never hidden.

## Rule D: product identification
- OCR results always go to a confirmation screen. With ≥ 2 candidates or products, nothing is preselected.
- Transfers (e.g. 352-384 → 61842-55) are shown explicitly.
- Never pick a "closest" product.

## Rule E: version integrity
A package contains statements from exactly one label file. The label file and its accepted date are displayed with the content.

## Rule F: offline claims
Do not write "works offline" or "funciona sin señal" in UI, docs or video until GATE-002 is marked PASS in `docs/20-open-decisions-and-risks.md` with device evidence.

## Rule G: REI and re-entry
- The guide does not cover REI. 40 CFR 170.409 prohibits entry while signs are posted.
- **Never** implement countdowns, timers, expiry times, "safe to enter" states, or re-entry notifications. That includes the Crew App.
- REI statements are `OUT_OF_GUIDE_SCOPE`: English + notice + the reviewed static line.
- Never generate or modify the federally prescribed warning sign. QR codes go only on a separate companion card labelled "Material de apoyo".

## Fail closed
When any guard, hash or validation is uncertain, the result is **unmatched**. A missing match is acceptable; a wrong match is a release-blocking critical error.

## Claims discipline
- No user validation exists.
- G1 has not been run (check README).
- Do not invent coverage numbers, test results, endorsements or API capabilities.
- Mark untested targets as "proposed".

## Secrets
No credentials in the repo, in `.kiro/`, or in steering. TTS credentials (if any) live in the local environment only.
