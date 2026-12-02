---
inclusion: always
---
# Product context: Etiqueta Viva

## What it is
A mobile-first, source-verifiable PWA for the safety sections of official EPA pesticide labels. Spanish safety content can appear only through the three governed pathways in ADR-002: an exact official product/version Spanish source with human-confirmed association, a human-VERIFIED EPA Spanish Translation Guide entry/template under the G1 capability gate, or a human translation independently reviewed and authorized for the exact statement/version. Every displayed Spanish statement keeps its English source visible and identifies its source. Everything else stays English with the notice **"Sin traducción oficial disponible en esta guía."**

It does **not** promise complete Spanish coverage, translate a whole label, compute re-entry clearance, or replace the label, the WPS central posting, or the prescribed warning sign. The label is the legal authority.

Kiroween 2026 entry, category Frankenstein: EPA PPLS label system + STGPL phrasebook + WPS posting regime + phone camera, offline storage and audio.

## Users (constructed from evidence; no interviews yet)
- Primary: pesticide handlers (mix, load, apply).
- Secondary: field workers, crew leaders, employers.
- Conditions: no signal, gloves, glare, time pressure, limited English.

## Status and gates (read the files, do not assume)
- Gate table: `README.md`. G1 result: `benchmark/g1/results/g1-results.json` (absent means not run).
- **G1 (GATE-001, capability-specific):** 20 real agricultural labels, coverage ≥ 60% of human-identified eligible statements, 0 negation errors, 0 false accepted translations, 100% human audit. It governs the Guide exact/template matching capability, its worker publication and its coverage/error claims. G1 is currently INCOMPLETE. It does not block independent ingestion, identity, PDF provenance, English-only UI, official-label review infrastructure, human-review infrastructure or employer tooling (ADR-001). If NO_GO, stop the Guide capability and do not lower the threshold without a recorded human decision (DEC-001).
- Official-label and human-reviewed Spanish have separate human approval/version gates (ADR-002) and are never counted in G1.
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
