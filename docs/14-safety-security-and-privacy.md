# 14 — Safety, Security and Privacy

Related: [10](10-spanish-matching-engine.md) · [15](15-testing-and-verification.md) · [20](20-open-decisions-and-risks.md) · steering [safety-and-content-rules](../.kiro/steering/safety-and-content-rules.md)

## 1. Release policy (safety-first)
- **SAFE-019.** A release is blocked if any of the following holds:
  - any critical error appears in the regression corpus (REG-*), or in the G1 audit for G1 labels;
  - any package fails the validators;
  - any shipped audio asset is not APPROVED;
  - any user-visible claim exceeds the evidence: "offline" before GATE-002, "audio reviewed" before GATE-003, or "validated by users" before G2.
- **Critical error** = a `MATCHED_*` result whose Spanish does not correspond to the English source. This includes negation reversal, number or unit change, route or PPE re-association, or a wrong template value.
- Fail closed: whenever unsure, show English + notice.

## 2. Risk assessment (FMEA-style)
- **Severity:** S4 = could directly cause harmful action (wrong first aid/PPE); S3 = misleading safety context; S2 = degraded usefulness; S1 = cosmetic.
- **Likelihood (pre-mitigation):** L4 likely · L3 possible · L2 unlikely · L1 rare.
- **Release-blocking** = must be mitigated and verified before any public build.

| ID | Failure mode | S | L | Detection | Mitigation | Residual | Blocking |
|---|---|---|---|---|---|---|---|
| R-01 | Wrong product identified (OCR misread, alias collision) | S4 | L3 | UT-OCR, UT-ALIAS, E2E-03 | Mandatory confirmation (FR-003); separate identity fields; multi-product choice (FR-004 AC3); no "closest match" | S4/L1 | Yes |
| R-02 | Incorrect label version (container older than default) | S3 | L3 | E2E-05 | Version list + confirmation + date always visible (FR-005, SAFE-005) | S3/L2 | Yes |
| R-03 | Wrong sentence boundary (two statements merged or one split) causing a false exact match | S4 | L2 | G1 audit; PBT-SEG-*; REG corpus | Exact match on the full key only; span matches need full-entry equality; no substring acceptance | S4/L1 | Yes |
| R-04 | Negation reversed or dropped | S4 | L2 | PBT-NORM-03, PBT-MATCH-02, G1 negation count | G-NEG guard; normalization never removes tokens; ingestion negation check (DATA-006) | S4/L1 | Yes |
| R-05 | Incorrect template value | S4 | L2 | PBT-TPL-*, G1 template errors | Templates inactive until verified; typed slots; ≤ 6 tokens; no negation in slots | S4/L1 | Yes |
| R-06 | Incorrect PPE association (item shown under the wrong header / reordered) | S4 | L2 | UT-PPE, REG fixtures, G1 audit | Structural `listHeaderId`; order check in the validator; UI renders by structure | S4/L1 | Yes |
| R-07 | Exposure routes confused (eye instruction shown as skin) | S4 | L2 | UT-ROUTE, G1 audit | G-ROUTE; route kept structurally | S4/L1 | Yes |
| R-08 | Unverified Spanish output (parsing error in the guide corpus) | S4 | L3 | DATA-006 review; PBT-PROV-01 | Only VERIFIED entries indexed; render-time hash check (FR-007 AC2) | S4/L1 | Yes |
| R-09 | Stale cached information (newer label exists) | S3 | L3 | Refresh report (DATA-015) | Staleness banner (FR-021); label date shown | S3/L2 | No (disclosed) |
| R-10 | Incomplete offline package | S3 | L2 | OFF-04 | Atomic save; integrity hash; refuse on mismatch (SAFE-016) | S3/L1 | Yes |
| R-11 | Misleading REI display (user infers re-entry is allowed) | S4 | L2 | UT-REI-01, PBT-REI-01, copy review | No countdown/timer/clearance anywhere (SAFE-013); REI shown as unmatched English + static "siga los letreros…" line; V9 says entry is prohibited while signs are posted | S4/L1 | Yes |
| R-12 | Audio asset mismatched to text | S4 | L2 | AUD-02 binding check | Content-addressed `assetId`; hash verification; APPROVED only (SAFE-017) | S4/L1 | Yes |
| R-13 | Companion card mistaken for the legal warning sign | S3 | L2 | Design review | Never styled like V9 sign; footer "Material de apoyo…" (SAFE-014); not placed on the sign (DEC-007) | S3/L1 | Yes (Phase 5 only) |
| R-14 | Users over-trust partial coverage ("everything is translated") | S3 | L3 | Copy review; usability check if possible | Coverage banner on every product (FR-013); notice text on every unmatched card | S3/L2 | Yes |
| R-15 | Registration signal word differs from the label's signal word | S2 | L2 | Validator cross-check | Show the **label's** signal word statement (matched or not); the registry field is metadata only | S2/L1 | No |
| R-16 | EPA schema drift breaks the build silently | S3 | L2 | Schema validation (DATA-001) | Fail on missing required fields; keep the old snapshot | S3/L1 | No |

## 3. Security
| Threat | Control |
|---|---|
| Tampered package or audio in transit or at the host | HTTPS; SHA-256 verified against the catalog; canonical hash inside the package |
| Malicious PDF exploiting the parser | Subprocess with timeout and memory limit; no JS/forms execution; only EPA-hosted PDFs fetched from API-listed names |
| XSS via label text | Text rendered as text nodes only (no `innerHTML`); CSP `default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; worker-src 'self' blob:; script-src 'self' 'wasm-unsafe-eval'` (the wasm allowance is needed for tesseract.js; verify in Phase 4) |
| Crafted deep links/QR | Strict ID regex; unknown → FR-014 |
| Supply chain | Lockfiles committed; `npm audit` / `pip-audit` in CI; pinned versions |
| Secrets | None needed at runtime. Build-time TTS credentials (if Polly) only in local env / CI secrets, never in the repo or `.kiro/` (steering security rule) |

## 4. Privacy (NFR-007; motivated by E17's retaliation concern)
- No accounts, no analytics, no crash reporting to third parties, no fingerprinting.
- Camera frames are processed in memory on device and never stored or transmitted. OCR crops are shown only on the confirm screen and then discarded.
- Saved products are stored locally only. Server access logs from static hosting are the only server-side data; the hosting choice should allow disabling or short retention (DEC-011).
- The QR/preload URLs contain product IDs only.

## 5. Content governance
- The guide corpus and its verification log are versioned in git; changes need review (steering rule).
- Any UI copy that touches safety (notice text, REI line, limitations screen) needs a recorded native-speaker review (NFR-013) and a decision entry (DEC-006 for REI copy).
