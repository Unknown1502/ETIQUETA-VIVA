# Protocol V3 — Stage 1: Real Problems (problem-first, before technology)

Access date for all sources: 2026-11-25. Tags: [VERIFIED FACT] read in the primary source · [INDEPENDENT EVIDENCE] credible third party · [INTERPRETATION] · [HYPOTHESIS] · [UNVERIFIED].
Prior candidates (Ghostlight, Lazarus Lab, HeatCall, Haunted House) were **not** used as seeds. P9 overlaps Lazarus Lab only because its evidence came up again independently; it is marked as such.

## Evidence ledger (Stage 1)

| ID | Source | Type | Date | Claim |
|---|---|---|---|---|
| E1 | cpsc.gov/s3fs-public/Resellers-Guide-Updated-Final-3-3-21.pdf | PRIMARY (regulator) | 2021-03 | "It is illegal to sell any recalled product" (CPSA §19, 15 U.S.C. §2068); applies to resale stores and online resellers; CPSC recalls "between 300 – 500 products" a year |
| E2 | cpsc.gov/Business--Manufacturing/Business-Education/ResaleThrift-Stores-Information-Center | PRIMARY | live | Rules apply to "thrift stores, consignment stores, charities and people holding yard sales and flea markets" |
| E3 | advocacy.consumerreports.org press release + CR evaluation (May–June 2026 fieldwork) | INDEPENDENT (consumer org, original evaluation) | 2026-09 | Banned infant products on all 4 marketplaces; **50 of the first 65** FB Marketplace listings reviewed were in-bed sleepers; 12/400 Mercari, 7/400 eBay, 2/49 Craigslist; all 4 got CR's lowest rating for catching unsafe listings before they go live; reported listings not removed on 3 platforms |
| E4 | datarescueproject.org/data-loss-report/ | INDEPENDENT (volunteer consortium) | 2026-08-18 | "Approximately 3,000-4,000 datasets have been removed from public access… status of others is unknown"; DataLumos is the primary rescue repository |
| E5 | pewresearch.org/data-labs/2024/05/17/when-online-content-disappears/ | INDEPENDENT (original study) | 2024-05-17 | 38% of 2013 pages gone; 21% of government pages and 23% of news pages have ≥1 broken link; 54% of Wikipedia pages have ≥1 dead reference link |
| E6 | federalregister.gov/d/2026-11094 (CMS-2454-IFC) + CMS fact sheet | PRIMARY | 2026-06-03 | Medicaid 80 h/month community-engagement requirement; states implement by **2027-01-01**; ex parte verification first; 30 days to respond if unverifiable |
| E7 | techcommunity.microsoft.com/…/4489835 | PRIMARY (vendor) | 2026-01-27 | SMTP AUTH Basic Auth "disabled by default for existing tenants" at end of Dec 2026; admins can re-enable |
| E8 | oig.ssa.gov news release 2026-07-02 (audit 032311) | PRIMARY | 2026-07-02 | 5.6M death records posted to the DMF in CY2025; **12,504 (0.22%) erroneous**; 45% of corrections lacked documentation |
| E9 | catalog.data.gov USGS DOW dataset; energy.gov UOW program | PRIMARY | 2022 / live | 117,672 documented unplugged orphaned wells; "hundreds of thousands of undocumented orphan wells leaking methane" |
| E10 | dataremote.com and telcloud.com summaries of FCC ECFS doc 26110076152 (WC Docket 26-252) | VENDOR (summarising a primary filing) | 2026-09/10 | Verizon §214 application: ~750,000 locations (2.7%) still on copper POTS in 9 states + DC; discontinuance on/after 2026-11-30; county objection: 48.5% lacking wireless coverage, 154 emergency calls in 6 months. **Primary FCC filing not opened → [UNVERIFIED] at primary level** |
| E11 | leomurta.github.io/papers/pimentel2019a.pdf (MSR 2019) | PRIMARY (peer-reviewed) | 2019 | 24.11% of notebooks ran without errors; ~4% reproduced original results |
| E12 | gao.gov/products/gao-17-574 | PRIMARY | 2017 | Transfer students (2004–2009 cohort) lost an estimated 43% of credits |
| E13 | epa.gov/pesticide-labels/bilingual-labeling | PRIMARY | updated 2026-10-13 | PRIA 5 Spanish-label deadlines: RUPs and ag Tox I by 2025-12-29; ag Tox II by 2027-12-29; antimicrobial Tox I 2026, Tox II 2028; **all others 2030-12-29** |
| E14 | epa.gov/pesticide-labels/accessing-spanish-pesticide-labels | PRIMARY | live | EPA's farmworker access path is a 10-step procedure in PPLS: search by Reg. No., open the "Español/Spanish" tab, "Copy and paste the URL link into your browser". The Spanish-language version of the instructions reads "[enlace disponible próximamente]" ("link coming soon"). "Not all pesticides in PPLS have a label with Spanish sections yet." Tip: "If you don't have WiFi or cell service in the field, take a picture of the information." |
| E15 | DOL NAWS Research Report 17 (2021–2022) | PRIMARY (federal survey) | 2023/24 | 57% of crop workers most comfortable in Spanish; reading English: **34% "not at all", 19% "a little"**; 80% of non-English-primary workers read Spanish "well"; 2% Indigenous primary language |
| E16 | EPA WPS revisions rule (2015) | PRIMARY | 2015-09 | EPA estimate: 10,000–20,000 physician-diagnosed pesticide poisonings a year in the WPS-covered workforce (dated estimate) |
| E17 | regulations.gov EPA-HQ-OPP-2023-0270-0035 (joint comment, 33 orgs incl. UFW, Farmworker Justice, Alianza Nacional de Campesinas, Migrant Clinicians Network) | PRIMARY (user-advocate statement) | 2023-08-21 | Needs stated: phone-camera access; offline ("cell phone signal reception and internet access may not be available"); low literacy → "symbols, colorful graphics, and even short videos"; QR codes "added to field posting signs used to enforce restricted entry intervals (REIs)"; Indigenous languages (Mixtec, Kanjobal, Zapotec); retaliation protection |

## Problem opportunities (11)

### P1 — Recalled and banned products resold secondhand (consumer protection / family care)
| Field | Content |
|---|---|
| User | Individual marketplace sellers; thrift/consignment intake staff; parents buying used gear |
| Problem | Sellers must know if an item is recalled or banned. The check is a manual keyword search per item on cpsc.gov |
| Evidence | E1, E2, E3 [VERIFIED FACT] |
| Workaround | Manual CPSC search; "When in doubt, throw it out" (E1); Mercari staff "manually reviews the marketplace daily" (E3) |
| Consequence | Infant deaths from sleep products (CPSC names "multiple infant deaths", E2 page); federal-law violation for sellers |
| Frequency | 300–500 recalls/year (E1); prevalence on FB Marketplace is extreme for one banned category (E3) |
| Product opportunity | Screen at the moment of listing or intake (photo or label) against the official recall and ban record |
| Demo potential | High: camera on a label shows a verdict and the CPSC record |
| Verification | CPSC recall records as ground truth; independent label photos as inputs |

### P2 — Removed federal datasets break research workflows (scientific research)
| Field | Content |
|---|---|
| User | Researchers, students, data librarians, journalists |
| Evidence | E4 [INDEPENDENT]; many university libguides (UMN, Claremont, UMaryland, Mines, UVA) teach users where rescued copies live → a manual librarian workaround exists [VERIFIED FACT: guides exist] |
| Workaround | DRP Tracker, DataLumos, Harvard LIL data.gov archive, BU "find lost data" search engine |
| Consequence | Broken analyses and time series; lost reproducibility |
| Frequency | Removal wave in 2025 plus continuing removals reported in 2026 (Guardian, 2026-05-07) [INDEPENDENT] |
| Opportunity | Dead URL or script → rescued copy → integrity check → patched code |
| Verification | Archive checksums; reproduce a published statistic |

### P3 — Link rot and content drift in published documents (knowledge infrastructure)
| Field | Content |
|---|---|
| User | Law librarians, journal editors, government web teams, researchers |
| Evidence | E5 [INDEPENDENT] |
| Workaround | InternetArchiveBot (Wikipedia only), Wayback per link, Perma.cc for *new* citations |
| Consequence | Cited evidence vanishes or silently changes |
| Opportunity | Remediate *existing* documents with archived versions dated to the citation |
| Verification | Memento timestamps; quoted text present in the snapshot |
| Demand caveat | [INTERPRETATION] 21% of government pages already carry broken links, which suggests owners give this low priority |

### P4 — Medicaid work-requirement proof, starting 2027 (public services / health coverage)
| Field | Content |
|---|---|
| User | Expansion adults 19–64, especially workers with irregular gig hours; navigators |
| Evidence | E6 [VERIFIED FACT] |
| Workaround | Pay stubs, hour logs, navigators |
| Consequence | Procedural loss of coverage |
| Opportunity | Assemble an 80 h/month proof packet |
| Verification | **Weak.** No independent acceptance oracle; state portals have no API |

### P5 — Legacy scanners lose scan-to-email (small business IT)
| Field | Content |
|---|---|
| User | SMB office managers and MSPs with Basic-Auth-only copiers |
| Evidence | E7 [VERIFIED FACT]; many dealer and vendor guides (SecureMFP, SMTP2GO, copier dealers) [VENDOR] |
| Workaround | Re-enable Basic Auth (allowed until a 2027 removal date), SMTP relay connector, third-party relay, OAuth firmware |
| Consequence | Office scanning stops |
| Opportunity | OAuth bridge for legacy devices |
| Verification | Strong: real delivered email |
| Caveat | Fixed-date change → a vendor swarm is already visible |

### P6 — Living people wrongly recorded as dead (digital identity)
| Field | Content |
|---|---|
| User | ~12,500 people/year (E8) and legal-aid advocates |
| Evidence | E8 [VERIFIED FACT] |
| Workaround | In-person SSA visit, then separate contact with banks, bureaus, IRS and Medicare [INTERPRETATION: the downstream cascade is inferred, not documented in E8] |
| Opportunity | A correction-cascade tracker |
| Verification | **Weak**; the demo would be letters only |

### P7 — Undocumented orphaned oil and gas wells (climate / environment)
| Field | Content |
|---|---|
| User | State regulators, plugging programs, landowners |
| Evidence | E9 [VERIFIED FACT] |
| Workaround | Field surveys; manual map review |
| Opportunity | Detect well symbols on USGS historical topo maps and diff them against state databases |
| Verification | Partial: documented wells give recall, but confirming an undocumented well needs fieldwork |

### P8 — Copper POTS shut-off and silent life-safety failures (communication infrastructure)
| Field | Content |
|---|---|
| User | Building/facility owners (fire-alarm communicators, elevator phones); rural residents; county emergency managers |
| Evidence | E10 (vendor summaries of a primary filing) → **primary [UNVERIFIED]** |
| Workaround | POTS-replacement vendors; manual line inventory |
| Opportunity | County risk map from FCC coverage data plus carrier areas; life-safety line inventory |
| Caveat | Vendor swarm |

### P9 — Computational notebooks don't re-run (scientific research) — *overlaps v1 "Lazarus Lab"*
| Field | Content |
|---|---|
| Evidence | E11 [VERIFIED FACT] |
| Opportunity | Rebuild the environment and re-execute |
| Verification | Strong: outputs stored in the `.ipynb` are known answers |
| Caveat | Mature incumbents (Binder/repo2docker, Code Ocean) plus coding agents |

### P10 — Transfer-credit loss (education)
| Field | Content |
|---|---|
| Evidence | E12 [VERIFIED FACT, but the cohort is 2004–2009] |
| Opportunity | Forecast credit loss before transferring |
| Verification | Official articulation agreements |
| Caveat | Transferology incumbent; dated evidence |

### P11 — Farmworkers cannot read the safety parts of pesticide labels (agriculture / worker safety / language access)
| Field | Content |
|---|---|
| User | Hired crop workers (57% Spanish-primary; 53% read little or no English, E15); pesticide handlers; crew leaders and employers who must post WPS information |
| Problem | The safety sections (signal word, first aid, PPE, precautions) are in English. Spanish is required only on a staggered schedule ending 2030 (E13). EPA's access route for workers is a desktop, English-only, 10-step procedure (E14) |
| Evidence | E13, E14, E15, E16, E17 [VERIFIED FACT]. A university app (PNASH "¡Etiquetas de pesticidas, ahora!") covers only **40 labels for apples and pears** in Washington (pnash.deohs.washington.edu) [VERIFIED FACT] |
| Current workaround | Photograph the central posting (EPA's own tip, E14); rely on employer training; NPIC Spanish line |
| Consequence | Pesticide exposure and poisoning (E16) |
| Frequency | Every application event: WPS requires central posting of each product applied [VERIFIED FACT, E14 describes the posting] |
| Product opportunity | Phone camera on the container or posting reads the Reg. No. and returns the official label's safety sections in Spanish (official EPA guide phrasing only), offline, with audio and REI status |
| Demo potential | High and tangible: an English-only RUP label becomes spoken Spanish safety instructions in seconds, with airplane mode on |
| Verification | Strong and independent: compare output against **registrant-submitted bilingual labels** already in PPLS (known answers); every sentence traceable to an EPA guide entry |

## Gate report — Stage 1

| Check | Result |
|---|---|
| 8–12 diverse problems | PASS (11 problems across consumer protection, research data, knowledge infrastructure, public services, SMB IT, identity, environment, telecom, science, education, agriculture) |
| Each with primary or independent evidence | PASS, except P8 (primary filing not opened → flagged) |
| Market-size statistics used as evidence of a software opportunity | None used |
| Weak verification identified early | P4, P6 flagged |

Decision: proceed to Stage 2 with all 11. The verification flags for P4 and P6 are carried into the WOW test.
