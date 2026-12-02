# ADR-001: Capability-specific gates

- Status: **Accepted by product-owner directive**
- Date: 2026-11-27
- Decision owner: PO
- Related: GATE-001 through GATE-004, DEC-001, `benchmark/g1/results/g1-results.json`

## Context

The original implementation workflow treated G1 as a global prerequisite for every product phase. G1 measures one specific claim: deterministic matching of English label statements to human-verified entries from the EPA Spanish Translation Guide over the frozen 20-label corpus. G1 is currently `INCOMPLETE`: no human gold, no Guide verification and no match audit exist, so coverage is not computable.

The global gate prevented work that cannot affect the G1 measurement, such as EPA response validation, PDF integrity, product confirmation, source-document storage, an English-only worker reader, review infrastructure, offline package integrity and QR companion cards.

## Decision

Replace the global phase-number gate with capability-specific gates.

| Capability | Development | Worker release/display gate | Claim gate |
|---|---|---|---|
| EPA ingestion, identity, PDF retrieval and provenance | Allowed | Correct identity, exact label and integrity checks must pass | No EPA endorsement or compliance claim |
| English extraction and worker display | Allowed | Parser failures and unreadable pages stay visible | No completeness claim without evidence |
| Guide exact/template matching | Allowed for testing and reviewer tooling | **G1 must be PASS**, and every used entry/template must have its own human verification | G1 alone governs Guide-matching coverage and error claims |
| Official product-specific Spanish document | Allowed | Exact product/version/source document, immutable hash, extraction state and human-confirmed association are required | Report separately from Guide coverage |
| Human-reviewed translation | Allowed | Qualified translator submission, independent reviewer, adjudication where needed, authorized approval, exact source/version binding and immutable audit are required | Report separately from Guide and official-label coverage |
| Offline behaviour | Allowed and desktop-testable | GATE-002 needs real-device airplane-mode evidence before an offline claim | Until then use testing-language copy |
| Audio | Eligibility logic allowed | GATE-003 and an APPROVED asset bound to the exact eligible Spanish text | No reviewed/offline-audio claim before evidence |
| REI/re-entry automation | Not allowed | GATE-004 plus a separate independently validated specification | No safe-entry or compliance claim |

G1 remains unchanged:

- frozen corpus and selection procedure unchanged;
- 60% threshold unchanged;
- zero negation errors and zero false accepted translations unchanged;
- human gold, independent review and complete match audit unchanged;
- human-dependent values remain `null` until measured;
- application test success never implies G1 PASS;
- official-label and human-reviewed content are never added to the G1 numerator.

The task gate hook must identify the capability under test. It blocks Guide worker publication and Guide release claims while G1 is not PASS. It does not block independent infrastructure tasks. When a task cannot be classified, it fails closed for Guide publication and emits a documented warning for infrastructure work.

## Consequences

- Engineering can finish and test the application without fabricating G1 evidence.
- A release may contain English-only packages, or separately governed official/human content, while the Guide capability remains disabled.
- Reports must show per-source counts and must never combine them into a misleading overall Spanish coverage percentage.
- Existing G1 history remains authoritative and read-only.

## Verification

Tests must assert that G1 remains `INCOMPLETE`, the corpus hash is unchanged, the threshold is 0.60, unverified Guide entries never reach worker packages, and application tests cannot write or infer a G1 PASS.
