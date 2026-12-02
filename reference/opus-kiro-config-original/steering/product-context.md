---
inclusion: always
---

# Product context: Etiqueta Viva

## What we are building
A mobile-first, offline-capable PWA. For pesticide products that our build pipeline has processed, it shows the **safety sections** of the official EPA-stamped label in Spanish, **only** where the EPA *Spanish Translation Guide for Pesticide Labeling* (STGPL, 2nd ed., Dec 2024) provides the exact wording. Every Spanish sentence is traceable to:
- the label file, page and English source; and
- the guide section, page and entry ID.

Anything else is shown in English with: **"Sin traducción oficial disponible en esta guía."**

Kiroween 2026 entry, category **Frankenstein**: three federal artifacts (the EPA PPLS label system, the STGPL phrasebook, the WPS posting regime) stitched together with a phone camera, offline storage and audio.

## Users (personas constructed from evidence; no interviews yet)
- **Primary:** pesticide handlers (mix/load/apply; must read labels).
- **Secondary:** field workers (use the central posting; may lack smartphones), crew leaders, farm employers.
- **Field conditions:** no signal, gloves, glare, time pressure, limited English (DOL NAWS: 34% read no English, 19% a little).

## What we never claim
- A complete or official translation of any label.
- That users validated this tool. **No user organisation has been contacted (G2 open).**
- "Works offline" before GATE-002 passes on real devices.
- Reviewed audio before GATE-003.
- Anything about when it is safe to re-enter a treated area.

## Gates (check status in README.md before starting work)
- **G1:** coverage ≥ 60% of eligible statements, 0 negation errors, 0 false accepted translations, 20 labels, human audit. If it is not PASS, do **not** work on Phase 1–6 tasks.
- **GATE-002** offline, **GATE-003** audio, **GATE-004** REI (blocked by design).

## Where things are
- Requirements register: `docs/02-product-requirements-document.md` (FR-, DATA-, SAFE-, NFR-, GATE- IDs).
- Kiro spec: `.kiro/specs/etiqueta-viva/`.
- Research baseline with evidence IDs: `reports/kiroween-v3/`.
- Decisions: `docs/20-open-decisions-and-risks.md`. Do not change scope without a DEC entry.

## Deadline context
Submission closes Fri 2026-12-04 2:00 PM PT. A complete, working worker experience (Phases 0–4) beats any peripheral feature.
