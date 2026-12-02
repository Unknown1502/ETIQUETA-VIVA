# Technical debt and release blockers

Captured: 2026-11-27. Severity describes release impact, not implementation effort.

| Area | Finding | Severity | Required resolution |
|---|---|---:|---|
| Policy | The old global G1 gate blocks unrelated infrastructure while G1 is INCOMPLETE | high | Replace with capability-specific gates; preserve G1 for Guide-matching claims and release eligibility |
| Policy | Steering I2 names only Guide/template Spanish while product code contains separate official-label and human-reviewed pathways | critical | Record distinct trust/provenance models in ADR-002 and steering; never collapse into a generic verified flag |
| Frontend | Plain JS app conflicts with strict TypeScript, Preact, `idb`, JSON i18n and Vite requirements | high | Incremental migration with regression tests captured first |
| Frontend | Current Node tests validate modules but not DOM flows, service-worker restart or IndexedDB in a browser | high | Add Vitest plus Playwright browser integration; retain physical-device gate separately |
| Offline | No real device or airplane-mode restart evidence | critical for offline claim | GATE-002 remains DEVICE_VERIFICATION_REQUIRED; keep testing-language copy |
| OCR | No installed OCR engine or tested camera recognition flow | high | Integrate a local engine or preserve manual fallback and mark OCR NOT_IMPLEMENTED/BLOCKED |
| Audio | No engine, approved assets or native-speaker review | high | Keep controls hidden; GATE-003 HUMAN_REVIEW_REQUIRED |
| Guide | 0 of 264 entries are human-verified | critical for Guide Spanish | Keep all Guide Spanish unavailable until humans verify it |
| G1 | 0 of 20 labels have human annotation; coverage is not computable | critical for G1 | Human annotation, adjudication and audit; no agent-generated verdicts |
| Official labels | Candidate association code exists, but no real association has been approved by a person | high | Keep candidates reviewer-only; preserve the exact source PDF and page evidence |
| Human review | Workflow infrastructure is tested with synthetic users only; no qualified translator/reviewer records exist | high | HUMAN_REVIEW_REQUIRED; do not present synthetic approvals as product evidence |
| Schemas | Required `schemas/*.v1.json` and Pydantic parity tests are absent | high | Add package, catalog, statement, audit and audio schemas before release |
| Lint | Full `ruff` baseline has 220 findings (172 auto-fixable) | medium | Fix behavior-neutral findings and inspect closure/style findings; do not mass-edit frozen evidence |
| Security | Review service has no external threat assessment or deployment hardening evidence | medium | Run local abuse tests, document trust boundary, then independently review before deployment |
| Deployment | No hosted worker app or review service exists | high | Build static release; deploy only after gates and secret/config review |
| Repository | Workspace is not Git-initialized; no Git status/history exists | high for competition | Initialize only with owner approval or supply a clean release repository; never claim commit history that does not exist |
| Kiro | Hook files pass manually, but Kiro-delivered execution is not proven | medium | Collect IDE event evidence; label manual commands as manual |
| UI copy | Spanish chrome has no recorded native-speaker review | high | Move to JSON resources and record NFR-013 human review before release |
| User validation | No user organisation has been contacted | high for claims | Keep G2 OPEN and make no user-validation claim |
| License | No confirmed OSI license decision/evidence | high for submission | Human owner selects and adds the license; do not infer consent |

## Non-defects that remain intentional

- No runtime LLM or translation API.
- No automatic fuzzy acceptance.
- No REI countdown, safe-entry state or clearance notification.
- No automatic product selection from OCR, QR or an alias.
- No Spanish on pending, stale, rejected, ambiguous or unavailable records.
- A missing translation is an acceptable result; an incorrect one is release-blocking.
