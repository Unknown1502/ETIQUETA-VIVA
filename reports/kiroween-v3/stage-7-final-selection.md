# Protocol V3 — Stage 7: Final Selection

## Finalist 1 (RECOMMENDED, conditional): **Etiqueta Viva**
*An official-Spanish, offline, spoken pesticide label for the people who work next to the chemicals.*

| Field | Content |
|---|---|
| Problem and evidence | 53% of US crop workers read little or no English (DOL NAWS 2021–22, E15). PRIA 5 requires Spanish safety sections only on a schedule running to **2030** (E13). EPA's access route for workers is a 10-step English-only PPLS procedure; its Spanish instructions read "enlace disponible próximamente" (E14). None of 6 sampled active RUPs had a post-deadline stamped label or Spanish safety text in PPLS (T5). EPA estimates 10,000–20,000 physician-diagnosed poisonings a year (E16, dated). 33 farmworker organisations asked for phone-camera access, offline use, low-literacy aids, and QR codes on REI signs (E17) |
| Target user | Pesticide handlers (primary); field workers (via posting/REI QR); crew leaders and employers (posting workflow) |
| Product | (1) Worker/handler PWA: camera or typed EPA Reg. No. → safety sections in official EPA Spanish, big icons, audio, offline. (2) Employer side: bilingual WPS central-posting sheet and REI field sign with QR codes. (3) Audit view: every sentence → label page ↔ guide section |
| Category fit | **Frankenstein**: a chimera of an Oracle APEX federal label registry, a 50-page PDF phrasebook, the WPS paper-posting regime, a phone camera and an offline voice. Avoid spooky styling on safety content; keep Halloween tone to the "Frankenstein" stitching story |
| Competitive differentiation | Any label versus PNASH's 40; official-text-only versus "contextual" translation; offline and audio versus the desktop PPLS route; posting/REI workflow requested by advocates (Stage 3) |
| Core demo (3 min) | 0:00 the problem in 3 numbers + EPA's "coming soon" link → 0:30 real RUP jug, camera, airplane mode, Spanish first aid and PPE spoken → 1:30 tap a line → EPA guide page; an unmatched sentence shows "sin traducción oficial" → 2:00 crew leader prints a bilingual posting + REI QR sign; the worker scans it → 2:30 the Kiro story: the hook that blocks any non-guide Spanish, PBT negation invariants, Crew App alert |
| Verification mechanism | Per-sentence audit trail made only of EPA-published artifacts; coverage % and negation-error count on a fixed set of real labels; registrant bilingual sections and PNASH translations as cross-checks where available |
| Architecture | Offline-first PWA (static) + pre-built JSON cache per product (sentences, guide matches, audio refs) + build-time pipeline: PPLS API → PDF → segmentation → exact/template matcher → audit JSON. The core claim needs no runtime LLM |
| Integration dependencies | EPA PPLS API and label PDFs (tested), EPA guide PDF (tested), OCR (on-device), TTS (pre-generated for the finite guide phrase set; Amazon Polly or browser voices — **not yet tested**) |
| Kiro involvement | Specs from E17's stated needs; PBT on normalization, the "output ⊆ guide" invariant and negation safety; hooks that run the benchmark on save and block unsafe output; steering with safety rules; MCP servers (PPLS, guide); a Power bundling both; a **Crew App** (weekly PPLS re-check of the farm's product list, REI-end messages, posting dashboard page) → eligible for Best Kiro Crew App |
| Complexity | Medium–high. The hard part is PDF segmentation plus matching, not the UI |
| Major risks | (1) Coverage below the gate (T6 naive 25–36%). (2) REI is outside the guide (T4); the exact CFR sign wording still needs verifying. (3) Product-level demand unvalidated. (4) Tone and theme fit. (5) Indigenous-language speakers not served (stated limit) |
| Likely judge reaction | "Real people, real law, real data, and it works offline." Main doubt: Kiro depth and design polish |
| Portfolio value | High: civic tech, data engineering, safety-critical design discipline |
| Startup potential (separate) | **Low–moderate.** The gap shrinks as 2030 approaches; label-data incumbents could add Spanish. A possible B2B angle (registrants drafting PRIA 5 translations; antimicrobial Tox I due 2026-12-29) is a [HYPOTHESIS] |

### Conditions before committing (gates)
- **G1, Day-1 spike (hard gate):** 20 real agricultural labels (≥ 10 Danger/Warning), segmented safety sentences mapped to exact or templated guide entries, **≥ 60% coverage and 0 negation errors** on a manually audited sample. Fail → NO-GO on Etiqueta Viva.
- **G2 (validation, before submission):** problem-level demand is already documented (E17). Product-level: contact at least one user organisation (e.g. PNASH, AFOP, Farmworker Justice, NPIC). This is an outward action for **you** to take; I have not contacted anyone.
- **G3:** verify the 40 CFR 170 bilingual warning-sign wording before showing any REI Spanish.
- **Ops:** credit request needs ID verification, deadline **Tue Dec 1, 12:00 PM PT**; slower over Thanksgiving (Stage 0).

## Finalist 2 (alternate, weaker): **Exhume**
Dead federal-data URL → rescued copy → integrity check → patched script → reproduced published statistic.
- Evidence: DRP 3,000–4,000 removed datasets (E4); librarian guides as the workaround.
- Weaknesses: discovery already served (findlostdata, DRP Tracker); DataLumos blocks scripted access (T10); demand tied to a fading 2025 wave; political-perception risk.
- Use only if G1 fails **and** a Day-1 spike shows reproducible integrity checks on ≥ 3 real removed datasets.

## Eliminated, with reasons
- C1 Banshee: clone (≥ 6 apps + RecallDesk + eBay AI).
- C9 Dowsing Rod: clone of published LBNL work.
- C4 Ghost Mailer: vendor swarm.
- C3 Possessed: demand not shown.
- C7 Lazarus: mature incumbents.
- C5: dashboard shape and unverified primary evidence.
- C8, C10: no independent completion proof.
- Transfer-credit: calculator shape.

## Recommendation
**Etiqueta Viva, conditional on G1.**
- It is the only candidate that passes differentiation (workflow-level), feasibility (tested end to end on live EPA sources), and verification (an all-EPA audit trail) together, with primary evidence of the problem and of what users asked for.
- It is **not** "strong enough" unconditionally: its central technical claim (coverage) and product-level demand are unproven. If G1 fails, the honest outcome is **NO CANDIDATE IS STRONG ENOUGH YET** (Exhume is a weak fallback, not a winner).
- This is not a promise of a top-1% finish. It is the candidate best aligned with the rubric's own words: "a real problem for a real audience", "public resources (like datasets) … combined in a unique way", "works end-to-end".
