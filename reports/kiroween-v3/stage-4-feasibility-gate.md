# Protocol V3 — Stage 4: Feasibility and Access Gate

All tests were run **from this machine on 2026-11-25** with `curl` or Python. A result is only recorded as "tested" if it was actually executed.

## Live access tests

| Test | Endpoint | Result |
|---|---|---|
| T1 EPA PPLS product API | `https://ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}` | **200, JSON, no auth.** Fields: `eparegno, productname, product_status, signal_word, rup_yn, active_ingredients, pdffiles[{pdffile, pdffile_accepted_date}], sites, pests, types, transfer_history`. Latency 1.7–3.0 s (3 runs) |
| T2 EPA label PDFs | `https://www3.epa.gov/pesticides/chem_search/ppls/{file from T1}` | **200** for 5 files (0.5–1.5 MB). One download was very slow (the 10-product probe exceeded 400 s in total). A guessed filename returned 404 → always use the API's `pdffile` value |
| T3 EPA Spanish Translation Guide (2nd ed., Dec 2024) | epa.gov PDF | **200**, 688 KB; `pdftotext -enc UTF-8` works in both layout and raw modes. Structure: three-column tables (When to use / English / Spanish), some templated blanks ("Contiene un ____") |
| T4 Guide coverage of re-entry intervals | grep of the guide | **Not covered.** Sections 6.1–6.10 cover KOOROC, RUP, misuse, signal words, first aid, precautionary statements, PPE, environmental and physical hazards, storage and disposal. **No REI / Agricultural Use Requirements statements** |
| T5 Spanish on recent RUP labels | 6 active RUPs (Lannate LV 352-384, Agri-Mek SC 100-1351, Warrior II 100-1295, Telone II 62719-32, Parazone 3SL 66222-130, Aztec 5481-9030) | Latest PPLS-stamped labels are dated 2017 – Sept 2025, **none after the 2025-12-29 RUP deadline**. Labels from 2025 contain **0** Spanish safety-section markers (Parazone has only the legacy Spanish signal-word line). Spanish-tab URLs were **not present** in the HTML I fetched → **INSUFFICIENT EVIDENCE** on how many registrant bilingual labels exist |
| T6 Exact-match spike | Safety sections of 2 real labels vs guide English (naive sentence split, exact normalized substring) | **25%** (Warrior II, 12/48) and **36%** (Parazone, 10/28). Inspected misses are mostly my parsing (bullet glyph "y", merged headings) and product-specific lines ("Contains Paraquat…", "activated charcoal") |
| T7 CPSC Recalls API | saferproducts.gov REST | 200 JSON; `Products.Model` often empty (C1 is eliminated anyway) |
| T8 Wayback CDX | web.archive.org/cdx | 200 JSON (C2/C3 usable) |
| T9 Memento TimeTravel aggregator | timetravel.mementoweb.org | **Timed out** (C3 risk) |
| T10 DataLumos search | datalumos.org | **403** to scripted access (C2 risk) |

## Gate per candidate

### C6 Etiqueta Viva
| Question | Answer |
|---|---|
| APIs accessible? | **Yes** (T1, T2, T3), public domain, no key, no account |
| Authentication / permissions? | None needed |
| Dataset accessible? | Yes; PPLS reports "over 170,000 current and historical labels… text-searchable PDF" |
| Licensing | US federal works. PNASH translations are CC BY-NC-SA: use only as an external test reference, **do not vendor them into an OSI-licensed repo** |
| End-to-end demo possible? | Yes: Reg. No. → label → mapped Spanish → audio, on real labels |
| When EPA is slow or down | Pre-extract a cache of the top-N agricultural products (sentence JSON plus guide phrases plus audio). The phone works offline from the cache. EPA is used only for refresh |
| Reliable during judging (Dec 16 – Jan 29)? | Yes if served as a static PWA plus a pre-built cache. No runtime LLM is needed for the core claim |
| Independent completion proof | Per-sentence audit record `{label file, page, English sentence, guide section and page, Spanish}`; every element is EPA-published and re-checkable by a judge |
| **Known risks found by testing** | (R1) The REI is **outside** the guide → handle it as a number plus the federally specified bilingual warning-sign text (40 CFR 170 sign "PELIGRO / PESTICIDAS / NO ENTRE"). Verify the exact sign wording from the CFR before use [UNVERIFIED in this run]. (R2) Coverage: naive 25–36%; the target needs better segmentation plus template slots. (R3) A registrant bilingual known-answer set may be small (T5) |

**Kill criterion (Day 1, before any UI work):** on 20 real agricultural labels, segmented safety sentences mapped to exact guide entries (with template slots) must reach **≥ 60% coverage with 0 negation errors** on a manually audited sample. If coverage is below 60%, the "official Spanish for any label" promise fails → NO-GO, fall back to the next finalist. The threshold is my proposal, derived from what a useful screen needs, not from any official rule. The user should confirm it.

**C6: PASS (conditional on the Day-1 coverage spike).**

### C2 Exhume
Wayback works (T8). DataLumos blocks scripted access (T10). Harvard LIL archive is reachable via redirect (307, not followed). Integrity metadata is untested. **INSUFFICIENT EVIDENCE → PARTIAL.**

### C3 Possessed
Wayback works (T8). The multi-archive aggregator timed out (T9) → Wayback only. **PARTIAL.**

## Gate report — Stage 4
| Candidate | Access | Demo-able end to end | Fallback | Result |
|---|---|---|---|---|
| C6 | Tested OK | Yes | Offline cache | **PASS (conditional: Day-1 coverage ≥ 60%)** |
| C2 | Partly blocked | Untested | Wayback only | PARTIAL / INSUFFICIENT EVIDENCE |
| C3 | Wayback only | Likely | — | PARTIAL |
