---
inclusion: always
---
# Product context: Etiqueta Viva

## What it is
A mobile-first PWA that shows the **safety sections** of official EPA-stamped pesticide labels in Spanish, **only** where the EPA *Spanish Translation Guide for Pesticide Labeling* (STGPL, 2nd ed., Dec 2024) gives the exact wording. Every Spanish sentence traces to a label file, page and English source, and to a guide section, page and entry ID. Everything else stays English with the notice **"Sin traducción oficial disponible en esta guía."**

It does **not** translate a whole label, compute re-entry clearance, or replace the label, the WPS central posting, or the prescribed warning sign. The label is the legal authority.

Kiroween 2026 entry, category Frankenstein: EPA PPLS label system + STGPL phrasebook + WPS posting regime + phone camera, offline storage and audio.

## Users (constructed from evidence; no interviews yet)
- Primary: pesticide handlers (mix, load, apply).
- Secondary: field workers, crew leaders, employers.
- Conditions: no signal, gloves, glare, time pressure, limited English.

## Status and gates (read the files, do not assume)
- Gate table: `README.md`. G1 result: `benchmark/g1/results/g1-results.json` (absent means not run).
- **G1 (GATE-001):** 20 real agricultural labels, coverage ≥ 60% of human-identified eligible statements, 0 negation errors, 0 false accepted translations, 100% human audit. If not PASS, Phase 1–6 tasks must not start. If NO_GO, stop and report; do not lower the threshold without a recorded human decision (DEC-001).
- GATE-002 offline, GATE-003 audio, GATE-004 REI (blocked by design).
- No user organisation has been contacted (G2 open).

## Where things are
- Requirements register: `docs/02-product-requirements-document.md`.
- Spec: `.kiro/specs/etiqueta-viva/` (requirements, design, tasks).
- Research baseline with evidence IDs: `reports/kiroween-v3/`.
- Decisions and risks: `docs/20-open-decisions-and-risks.md`. Do not change scope without a DEC entry.
- Original pre-revision Kiro config (reference only, not loaded): `reference/opus-kiro-config-original/`.

## Deadline context
Submission closes Fri 2026-12-04 2:00 PM PT. A complete, working worker experience (Phases 0–4) outranks peripheral features.
