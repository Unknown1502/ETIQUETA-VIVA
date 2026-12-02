# 05 — Non-Functional Requirements

Related: [02](02-product-requirements-document.md) · [13 offline](13-offline-pwa-and-audio.md) · [15 tests](15-testing-and-verification.md) · [18 ops](18-deployment-and-operations.md)

**All numeric targets are PROPOSED engineering objectives. None has been measured.** Measurement method is given for each. Reference devices are to be chosen in Phase 4 (DEC-004): at least one mid-range Android (Chrome) and one iPhone (Safari). The specific models are TBD.

| ID | Area | Target (proposed) | Measurement |
|---|---|---|---|
| NFR-001 | Performance | Cached product screen interactive ≤ 1.5 s after confirmation on the reference Android; ≤ 3 user interactions from scan result to safety content | Playwright trace + manual stopwatch on device; interaction count per E2E script |
| NFR-002 | OCR latency | Candidates ≤ 5 s from capture on the reference Android; OCR assets ≤ 6 MB cached | On-device timing log (local only) |
| NFR-003 | Offline | After a package is saved, journeys J-HAN-1 and J-WRK-1 complete in airplane mode with no request errors | OFF-01…OFF-08 on ≥ 2 real devices (GATE-002) |
| NFR-004 | Size budgets | App shell (HTML/JS/CSS) ≤ 400 KB gzip; per-product package JSON ≤ 300 KB; per-product audio ≤ 3 MB; full MVP catalog download ≤ 60 MB | Build report script `scripts/size-report` |
| NFR-005 | Accessibility | WCAG 2.2 AA contrast (≥ 4.5:1 text, ≥ 3:1 large/UI); touch targets ≥ 56×56 CSS px (exceeds WCAG 2.5.8 minimum; chosen for gloves); base text ≥ 18 px, Spanish safety text ≥ 22 px; usable at 200% font scaling; every icon has a visible text label; screen-reader names on all controls; `lang="es"` on Spanish nodes, `lang="en"` on English | axe-core in CI + manual TalkBack/VoiceOver pass (A11Y-*) |
| NFR-006 | Demo reliability | Judging demo needs no live EPA request; the app works from static hosting and from a local build | E2E run with network blocked to `*.epa.gov` |
| NFR-007 | Security and privacy | No accounts; no analytics or third-party scripts; no image or text leaves the device; CSP `default-src 'self'`; HTTPS only | CSP header test; network log review in E2E |
| NFR-008 | Maintainability | Python typed (mypy strict on `ev_pipeline.match` and `ev_pipeline.guide`); TS strict; JSON Schemas versioned; ≥ 90% branch coverage on matcher and normalizer modules | CI reports |
| NFR-009 | Deterministic builds | Same inputs + same tool versions → byte-identical package JSON (canonical JSON: sorted keys, UTF-8, `\n`, no floats in identity fields) | REG-DET-01: build twice, diff hashes |
| NFR-010 | Pipeline throughput | ≤ 60 s per label on a developer laptop (excluding download); 500-label catalog builds in one run | Timing in the pipeline run report |
| NFR-011 | Data freshness | PPLS re-check ≤ 30 days before a release; guide edition checked at each release | DATA-015 report |
| NFR-012 | Browser support | Android Chrome (current and previous major) is primary; iOS Safari 17+ secondary (camera + service worker behaviour must be verified, DEC-004) | Device matrix in [15](15-testing-and-verification.md) |
| NFR-013 | Spanish UI review | All UI chrome reviewed by ≥ 1 native Spanish speaker; plain-language level; reviewer and date recorded | Review log `docs/reviews/spanish-ui.md` (created at review time) |
