# Protocol V3 — Stage 2: Product Concepts + WOW Test

Ten concepts from the 11 problems, with no category quotas. A category is named only where the official definition (Stage 0 §1) literally fits.

## WOW test (all 10)

| # | Concept (problem) | Judge gets the problem at once? | Surprising but useful interaction? | Tangible output? | Real work, not a wrapper? | Claim independently checkable? | Memorable before/after? | Verdict |
|---|---|---|---|---|---|---|---|---|
| C1 | **Banshee**: recall/ban screen at listing or intake (P1) | Yes | Camera on a label → wail + CPSC record | Yes | Yes | Yes (CPSC records) | Yes | **ADVANCE** |
| C2 | **Exhume**: dead federal-data URL → rescued copy, integrity check, patched script (P2) | Mostly | Broken notebook re-runs and reproduces a published number | Yes | Yes | Yes (checksums, published statistic) | Yes | **ADVANCE** |
| C3 | **Possessed**: find dead and "possessed" (domain-squatted) links in a document; resurrect the version dated to the citation (P3) | Yes | Court opinion → archived snapshot dated to the citation, with the quoted passage highlighted | Yes | Yes | Yes (Memento timestamps, quoted text) | Yes | **ADVANCE** |
| C4 | **Ghost Mailer**: OAuth bridge so Basic-Auth scanners keep emailing (P5) | Yes (for IT) | Paper → email arrives | Yes | Yes | Yes (real delivery) | Moderate | ADVANCE (to the competitor check) |
| C5 | **Dead Line**: county copper-cut risk map + objection-comment generator (P8) | Partly | Map of households with no wireless fallback | Map + filing draft | Partly (analysis) | Partly | Weak | **REJECT**: dashboard-shaped; primary evidence not opened |
| C6 | **Etiqueta Viva**: phone camera on a pesticide container or WPS posting → the label's safety sections in official EPA Spanish, offline, with audio and REI status (P11) | Yes | English-only RUP label → spoken Spanish first aid, in airplane mode, every line traceable to EPA's guide | Yes (screen, audio, printable QR field sign) | Yes (deterministic phrase engine over 170k labels) | Yes (exact identity with the EPA guide; registrant bilingual labels where they exist) | Yes | **ADVANCE** |
| C7 | **Lazarus**: notebook environment resurrection (P9) | For technical judges | Notebook re-runs and matches its stored outputs | Yes | Yes | Yes (stored outputs) | Moderate | ADVANCE (to the competitor check) |
| C8 | **Not Dead Yet**: erroneous-death correction cascade (P6) | Yes | Letters + tracker | Letters | Mostly document assembly | **No** independent completion proof within a demo | Emotional only | **REJECT**: fails verification; letter generator |
| C9 | **Dowsing Rod**: undocumented-well candidates from historical topo maps (P7) | Yes | 1920s map symbol → modern satellite overlay | Yes | Yes | Partial (only documented wells are verifiable) | Yes | ADVANCE (to the competitor check) |
| C10 | Medicaid 80-hour proof packet (P4) | Yes | Packet assembly | PDF | Document assembly | **No** (no acceptance oracle, no state API) | Weak | **REJECT** |
| — | Transfer-credit forecast (P10) | Yes | Forecast | Report | Lookup | Partial | Weak | **REJECT**: calculator-shaped; 2004–09 evidence |

## Full concept cards (advanced concepts)

### C6 — Etiqueta Viva ("living label")
| Field | Content |
|---|---|
| Target user | (1) Pesticide **handlers** who must read labels (mix/load/apply); (2) field **workers** who rely on the WPS central posting and REI field signs; (3) crew leaders and employers who must post the information |
| Painful workflow | EPA's documented route: open PPLS on a desktop-style site, search the Reg. No., open the Español tab, copy-paste a URL. Instructions are in English only; the Spanish instructions say "enlace disponible próximamente". Most labels have no Spanish until 2027–2030 (E13, E14) |
| Why alternatives fall short | PNASH app: 40 labels, one crop pair, one state. PPLS: Spanish only where registrants have submitted it. Registrant QR codes: not yet widespread [HYPOTHESIS]. NPIC: phone line, not at-the-jug |
| Intervention | Read the EPA Reg. No. (camera OCR or typed) → PPLS API → latest stamped label → extract the safety sections → map each English sentence to the **EPA Spanish Translation Guide** entry with *identical* English (templated slots allowed) → show and speak Spanish. Unmatched sentences are shown in English with "sin traducción oficial". Never machine-translate a safety sentence |
| Unusual capability | An offline, audio, any-label official-Spanish rendering: three federal artifacts that were never designed to work together (an Oracle APEX label registry, a 50-page PDF phrasebook, the WPS posting regime) stitched into one pocket tool |
| First 30-second demo | Real RUP label (e.g. Lannate LV, "DANGER", English only in PPLS) → camera → airplane mode on → Spanish signal word, first aid and PPE spoken aloud; tap any line → EPA guide page and section number |
| Core claim to prove | "Every Spanish sentence shown is verbatim EPA guide text whose English counterpart is verbatim on the official label." Plus a measured coverage % on N real labels |
| Verification oracle | (a) Exact-identity audit trail per sentence (label text ↔ guide English ↔ guide Spanish), all EPA-published. (b) Registrant-submitted Spanish sections, where they exist, as known answers. (c) PNASH human translations (40 labels) as a semantic cross-check |
| Integrations | EPA PPLS REST (`ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}`, tested 200 OK); label PDFs (`www3.epa.gov/pesticides/chem_search/ppls/…pdf`, tested); STGPL 2nd ed. PDF (tested); on-device OCR; pre-generated audio for the finite guide phrase set |
| Technical challenge | Sentence segmentation on messy label PDFs (bullets, columns, booklet layouts); template-slot matching ("Contiene un ____"); negation safety (never confuse "induce vomiting" with "do not induce vomiting"); offline packaging |
| Kiro use (genuine) | Specs written from the advocates' stated needs (E17); **PBT** on normalization and the invariant "output ⊆ guide Spanish"; **hooks** that run the coverage + safety benchmark on every save and block non-guide output; **steering** with the safety rules; **MCP** servers for PPLS and the guide; a **Power** bundling both; a **Crew App** on the employer side (weekly PPLS re-check of the farm's product list, REI-expiry messages to the crew leader's channel, posting-sheet dashboard page) |
| Category | **Frankenstein** (incompatible federal artifacts + camera + offline voice). Costume Contest is possible, but spooky styling on a worker-safety tool carries a tone risk |

### C1 — Banshee
User: resellers, thrift intake, parents. Oracle: CPSC records. Kiro: CPSC MCP, Crew cron for new recalls. Challenge: matching without model numbers. Category: Costume Contest.

### C2 — Exhume
User: researchers and data librarians. Intervention: scan a repo or notebook for dead federal-data URLs → find rescued copies (DataLumos, Harvard LIL archive, Internet Archive) → verify integrity → patch → re-run → match a published statistic. Category: Resurrection (dead government data tools, e.g. removed web tools) [INTERPRETATION: fit is arguable].

### C3 — Possessed
User: law librarians, journal and OER editors. Intervention: PDF in → link status (dead / drifted / domain-squatted) → Memento lookup dated to the citation → quoted text verified in the snapshot → Robust-Links output. Category: Resurrection (weak) or Costume Contest.

### C4 — Ghost Mailer · C7 — Lazarus · C9 — Dowsing Rod
Carried to Stage 3 only for the competitor check (see that file).

## Gate report — Stage 2
- Advanced: C6, C1, C2, C3, C4, C7, C9.
- Rejected: C5 (dashboard-shaped, unverified primary evidence), C8 and C10 (no independent completion proof), transfer-credit (calculator).
- No concept was kept to fill a quota.
