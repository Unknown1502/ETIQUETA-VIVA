# ADR-002: Verified Spanish sources

- Status: **Accepted by product-owner directive**
- Date: 2026-11-27
- Decision owner: PO, with SAF/ES human actions still required for content approval
- Related: SAFE-001 through SAFE-012, DATA-006, GATE-001

## Context

The first safety invariant allowed only Spanish copied byte-for-byte from a human-verified EPA Spanish Translation Guide entry or a verified finite template. The product now needs two additional governed pathways without weakening the original Guide path or introducing machine translation.

A generic `verified=true` property cannot represent these sources. They have different authorities, review requirements, version risks and audit records.

## Decision

Spanish safety content has exactly three source pathways. No other pathway is display-eligible.

### A. Official product-specific Spanish document

Status: `VERIFIED_OFFICIAL_LABEL`.

Required evidence:

- exact EPA registration/product identity;
- exact applicable label/document identity and publication/version date;
- official source location;
- preserved original document;
- document SHA-256 and byte length;
- extraction method and extraction/review state;
- English source statement and its label page/span;
- Spanish source page/span in that exact official document;
- a recorded human confirmation that the extracted Spanish span corresponds to the English statement;
- a stale check against the package's exact product and label version.

Official publication proves the source document's identity. It does not automatically prove the extraction or English-Spanish sentence association. A machine-proposed association stays `PENDING_REVIEW`.

### B. EPA Spanish Translation Guide

Statuses: `VERIFIED_GUIDE_EXACT`, `VERIFIED_GUIDE_TEMPLATE`.

Required evidence:

- exact label English and page/span;
- Guide edition, source PDF hash, section, page and entry ID;
- byte-identical Guide Spanish;
- human verification of the exact entry against the Guide PDF;
- deterministic exact match, or one explicitly human-validated finite template rule;
- negation, number, unit, PPE, route and ambiguity guards;
- G1 capability release gate PASS before worker publication.

An extracted but unverified Guide pair is reviewer-only. Templates remain disabled until a human validates each rule.

### C. Human-reviewed translation

Status: `HUMAN_REVIEWED`.

Required workflow and evidence:

1. request bound to exact label statement and hash;
2. qualified bilingual translator assignment;
3. translation submission;
4. independent reviewer assignment (not the translator);
5. automatic hard checks and human review;
6. disagreement state where applicable;
7. adjudication by an authorized, distinct human when required;
8. authorized approval;
9. immutable versioned publication;
10. hash-chained audit history.

No agent may invent a reviewer, role, qualification, signature, approval, adjudication or completion date.

## Shared worker invariant

Only these approved statuses may carry worker-facing Spanish:

- `VERIFIED_OFFICIAL_LABEL`
- `VERIFIED_GUIDE_EXACT`
- `VERIFIED_GUIDE_TEMPLATE`
- `HUMAN_REVIEWED`

The remaining statuses carry no worker-facing Spanish:

- `PENDING_REVIEW`
- `AMBIGUOUS`
- `UNAVAILABLE`
- `REJECTED`
- `STALE_VERSION`

Every displayed Spanish statement keeps the original English visible and exposes its source and version. Unknown statuses fail closed. Missing provenance, wrong product/version, stale content, unresolved disagreement, changed negation/quantity/unit, unauthorized approval and unverified templates all reject display.

### Worker presentation of statements without Spanish (DEC-024)

A statement without eligible Spanish shows the English and the exact I8 notice "Sin traducción oficial disponible en esta guía." in every UI language. The reason is shown separately as a display-only chip:
- `PENDING_HUMAN_REVIEW` for status `PENDING_REVIEW`;
- `OCR_REQUIRED` when the statement's page is in the label's `unreadablePages` (the chip also appears in the unreadable-pages banner);
- `NOT_IN_SOURCE` only for confirmed source absence. No package field records confirmed absence yet, so this chip is not shown today.

`UNAVAILABLE` is not evidence of source absence. It is produced for unparsed statements, Guide no-match, Spanish printed on the label that could not be aligned, and the merge safety net, and published statements carry no reason. Generic `UNAVAILABLE`, `AMBIGUOUS`, `REJECTED` and `STALE_VERSION` get no chip. The RenderGuard keeps their canonical status (it demotes only an eligible status that fails a guard, to `UNAVAILABLE`). Reason codes are not statuses and never make Spanish displayable.

### Path A wording and status name (DEC-025)

The status name `VERIFIED_OFFICIAL_LABEL` is unchanged. Renaming it to `HUMAN_VERIFIED_LABEL_ASSOCIATION` is deferred. Worker and console text describes Path A as "Spanish text in EPA-accepted labeling" with a human-confirmed association. It never states or implies that EPA reviewed or approved the Spanish wording.

## Metrics

Report Guide exact, Guide template, official-label, human-reviewed, pending, ambiguous, unavailable, rejected and stale counts separately. Do not sum the first four into a single coverage percentage. Only Guide exact/template results participate in G1, under the unchanged G1 protocol.

## Consequences

- I1 remains unchanged: no LLM, machine translation or automatic Spanish generation.
- Existing Guide verification and G1 requirements become stricter release constraints on Path B, not weaker ones.
- Official and human content need distinct schemas, validation and source screens.
