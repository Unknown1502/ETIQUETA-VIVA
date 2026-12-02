# Protocol V3 — Stage 3: Competitive Intelligence

Rule applied: competitors are evidence about the market, not automatic kills. A feature clone without a demonstrable differentiator **is** a kill. "Hackathon novelty" and "startup defensibility" are judged separately.

## Evidence ledger (Stage 3)

| ID | Source | Type | Claim |
|---|---|---|---|
| E18 | cpsc.gov/Newsroom/News-Releases/2019/CPSC-Releases-New-Recall-App; cpsc.gov/Data | PRIMARY | CPSC has its own recall-search app |
| E19 | getkeptapp.com; recallornot.com; apps.apple.com RecallSentry; RecallGuard (FB post); centerforrecallsafety.com; recallscope.com | VENDOR pages | At least six consumer recall checkers, several with barcode scanning and household-inventory alerts |
| E20 | dev.to/dronzer2code/… ("We Searched eBay for 237 Recalled Products…") + github.com/SoumyaEXE/recalldesk | INDEPENDENT (builder write-up) | **RecallDesk** (Oct 2026 hackathon entry; $15/mo per shop, $49 per consignment event) already does the thrift/consignment weekly "DO NOT SELL / CHECK LABEL" workflow. Only 45 of 12,562 eBay listings named the model |
| E21 | ebay.com product-safety policy; investigatetv.com (2023) | PRIMARY + INDEPENDENT | eBay runs automated product-safety filters ("blocked 4.8 million listings in 2022") |
| E22 | pnash.deohs.washington.edu "¡Etiquetas de pesticidas, ahora!" | PRIMARY (university) | 40 labels (apple/pear), offline, EN/ES "contextual Spanish translations", CC BY-NC-SA translations 2020–2022, WA label search via PICOL |
| E23 | epa.gov/pesticide-labels/accessing-spanish-pesticide-labels; epa.gov PALM app page | PRIMARY | EPA's Spanish access = PPLS Español tab (sparse). EPA's mobile app PALM is for mitigation menus, not language |
| E24 | atcoordinates.info (2025-03-19); libguides (UMN, UVA, Mines, Claremont, UMaryland); findlostdata.org | INDEPENDENT | DRP Tracker, DataLumos, Harvard LIL data.gov archive, and the BU "find lost data" cross-repository search engine exist. findlostdata's coverage, URL-lookup and integrity features: **INSUFFICIENT EVIDENCE** (not stated on its page) |
| E25 | Vice/TechCrunch on InternetArchiveBot; meta.wikimedia.org | INDEPENDENT | IABot fixed millions of Wikipedia links; Perma.cc and the Wayback extension cover new citations and per-link lookups |
| E26 | osti.gov/biblio/2452768; pubs.acs.org (Ciulla et al., ES&T 2024) | PRIMARY | LBNL released a U-Net model, code, vetting tool and **1,301 candidate undocumented wells** for 4 counties; accuracy 31–98% by setting |
| E27 | securemfp.io; smtp2go.com; many copier dealers | VENDOR | Commercial scan-to-email migration offers already marketed for the Dec 2026 change |

## Comparison by candidate

### C6 Etiqueta Viva
| Alternative | What it solves | Users | Gap that remains |
|---|---|---|---|
| EPA PPLS Español tab (E23) | Official Spanish **if** the registrant submitted it | Anyone with a browser and English instructions | Sparse coverage; 10-step English-only procedure; no offline use, audio, or posting/REI workflow |
| PNASH app (E22) | Offline EN/ES for **40** tree-fruit labels | WA apple/pear | Coverage (40 of tens of thousands of products); manual curation; translations are "contextual", not EPA guide text |
| Registrant QR codes / Spanish labels | Allowed by PRIA 5 ("scannable technology") | Product-specific | Rolling deadlines to 2030; old containers stay in circulation [INTERPRETATION] |
| NPIC (Spanish phone line) | Expert Q&A | Anyone with signal | Not at the container; no label-specific text |
| Commercial label databases (CDMS, Greenbook, Agrian) | Label PDFs for dealers and growers | Ag retail | English PDFs; not worker-facing [HYPOTHESIS: not verified page by page] |

**Why a real user would switch:** a handler gets their own product's safety sections in Spanish, offline and spoken, in seconds, from official text, and can do it for **any** registered product. An employer gets a printable bilingual posting and an REI sign with QR codes, which advocates explicitly asked for (E17).
**Verdict:** differentiation is **workflow-level** and demonstrable. **PASS.**
**Startup lens (separate):** label-data companies could add Spanish, and the problem shrinks as 2030 compliance arrives → defensibility is **low–moderate**. A possible B2B angle is registrants drafting PRIA 5 translations [HYPOTHESIS].

### C1 Banshee
At least six consumer apps (E19), the CPSC app (E18), eBay AI filtering (E21), and **RecallDesk** already covering the exact thrift/consignment workflow (E20). The remaining differentiator, image-based detection of *banned categories* on FB/Mercari, has no platform access (no public API; scraping conflicts with Meta terms). **Verdict: FAIL (feature clone). Eliminated.**

### C2 Exhume
Discovery is served (DRP Tracker, findlostdata, libguides). Integrity verification, code patching and reproduction of a published result are **not** evidenced as served → a real but narrower gap. Demand is tied to a 2025 removal wave plus continuing 2026 removals (E4). **Verdict: PARTIAL.**

### C3 Possessed
Wikipedia is covered (IABot); new citations are covered (Perma.cc, Robust Links). Remediating *existing* non-Wikipedia documents is less served, but owner demand is weak (Stage 1 P3 caveat). **Verdict: PARTIAL**, with weak demand.

### C4 Ghost Mailer
Commercial offers (E27), Microsoft's own relay options, admin re-enable until a 2027 removal date, and an open-source OAuth proxy that I know of but **did not re-verify in this run** [UNVERIFIED]. **Verdict: FAIL** (no credible differentiator found).

### C7 Lazarus
Binder/repo2docker and Code Ocean are mature; general coding agents now attempt this too [INTERPRETATION]. This repeats v1's Lazarus Lab without new evidence of an unserved user. **Verdict: PARTIAL → not advanced.**

### C9 Dowsing Rod
The published LBNL model, vetting tool and candidate set (E26) make the core a re-implementation. No evidenced landowner demand. **Verdict: FAIL (clone of public research). Eliminated.**

## Gate report — Stage 3
| Concept | Differentiation | Result |
|---|---|---|
| C6 Etiqueta Viva | Workflow-level (coverage + offline + audio + official-only + posting/REI) | **PASS** |
| C2 Exhume | Narrower (integrity + reproduction) | PARTIAL |
| C3 Possessed | Real gap, weak demand | PARTIAL |
| C1, C4, C9 | Clone | FAIL → eliminated |
| C7 | Mature incumbents, no new user evidence | PARTIAL → not advanced |

Carry to Stage 4: **C6, C2, C3.**
