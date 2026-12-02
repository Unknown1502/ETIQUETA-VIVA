# G1 corpus selection log

Seed 20261126. Source: EPA RUP report (3/6/2025), 927 registration numbers, sorted by (company, product), shuffled with `random.Random(20261126)`.
Forced includes (docs/16 §2.3): 100-1295, 89432-1. Diversity cap: at most 3 labels per registrant (deviation from plain 'first 20', needed for the >= 8 registrants constraint).
Run took 2500s. Candidates examined: 31.

## Constraint check

| Constraint | Result |
|---|---|
| count == 20 | PASS |
| >= 10 DANGER/WARNING on label | PASS |
| >= 8 registrants | PASS |
| >= 3 formulation types | PASS |
| >= 2 booklet-style labels | PASS |
| >= 2 labels with first-aid tables | PASS |
| includes 000100-01295-20250703 | PASS |
| includes 089432-00001-20250821 | PASS |

DANGER/WARNING on label: 12. Registrants: 15. Formulation types: ['Emulsifiable Concentrate', 'Granular', 'Pressurized Gas', 'Pressurized Liquid', 'Soluble Concentrate', 'Wettable Powder'].

## Candidate log

| # | Reg. No. | Result | Detail |
|---|---|---|---|
| 1 | 100-1295 | ACCEPT | 000100-01295-20250703; SYNGENTA CROP PROTECTION, LLC; label signal WARNING; 61 pages |
| 2 | 89432-1 | ACCEPT | 089432-00001-20250821; NANJING RED SUN BIOCHEMISTRY CO., LTD.; label signal DANGER; 50 pages |
| 3 | 89168-79 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 4 | 363-15 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 5 | 100-1615 | ACCEPT | 000100-01615-20220401; SYNGENTA CROP PROTECTION, LLC; label signal WARNING; 18 pages |
| 6 | 87290-35 | ACCEPT | 087290-00035-20220824; GENERIC CROP SCIENCE, LCC; label signal DANGER; 49 pages |
| 7 | 7173-299 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 8 | 42177-33 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 9 | 42750-101 | ACCEPT | 042750-00101-20050630; ALBAUGH, LLC; label signal None; 37 pages |
| 10 | 5905-640 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 11 | 5481-577 | ACCEPT | 005481-00577-20170801; AMVAC CHEMICAL CORPORATION; label signal None; 8 pages |
| 12 | 5785-22 | ACCEPT | 005785-00022-20260817; LANXESS CORPORATION; label signal None; 43 pages |
| 13 | 82024-1 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 14 | 11220-39 | ACCEPT | 011220-00039-20221202; TRICAL, INC.; label signal None; 48 pages |
| 15 | 89491-1 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 16 | 89167-98 | ACCEPT | 089167-00098-20210802; AXION AG PRODUCTS, LLC; label signal WARNING; 21 pages |
| 17 | 264-840 | ACCEPT | 000264-00840-20191007; BAYER CROPSCIENCE, LLC; label signal WARNING; 34 pages |
| 18 | 70506-346 | ACCEPT | 070506-00346-20240228; UPL NA, INC.; label signal WARNING; 29 pages |
| 19 | 42750-157 | ACCEPT | 042750-00157-20250303; ALBAUGH, LLC; label signal CAUTION; 12 pages |
| 20 | 279-3332 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 21 | 5481-482 | SKIP | status Inactive |
| 22 | 279-3329 | ACCEPT | 000279-03329-20211119; FMC CORPORATION; label signal WARNING; 44 pages |
| 23 | 81927-64 | ACCEPT | 081927-00064-20171019; ALLIGARE, LLC; label signal CAUTION; 18 pages |
| 24 | 34704-1078 | ACCEPT | 034704-01078-20250709; LOVELAND PRODUCTS, INC.; label signal WARNING; 29 pages |
| 25 | 8536-2 | SKIP | download error: https://www3.epa.gov/pesticides/chem_search/ppls/008536-00002-20200925.pdf: 200 file too large: 59629968 bytes |
| 26 | 279-3380 | ACCEPT | 000279-03380-20260629; FMC CORPORATION; label signal WARNING; 33 pages |
| 27 | 279-3315 | ACCEPT | 000279-03315-20211119; FMC CORPORATION; label signal CAUTION; 41 pages |
| 28 | 6704-87 | SKIP | no AGRICULTURAL USE REQUIREMENTS header found |
| 29 | 19713-568 | ACCEPT | 019713-00568-20210521; DREXEL CHEMICAL COMPANY; label signal WARNING; 15 pages |
| 30 | 100-1442 | ACCEPT | 000100-01442-20221214; SYNGENTA CROP PROTECTION, LLC; label signal CAUTION; 38 pages |
| 31 | 62719-370 | ACCEPT | 062719-00370-20030313; CORTEVA AGRISCIENCE, LLC; label signal WARNING; 18 pages |

Selection looked only at PPLS metadata and text structure. It did not look at matcher output.

## Refresh note (offline, no label changed)

Signal-word detection was corrected to accept forms such as `WARNING AVISO` and `DANGER • PELIGRO • POISON`. Derived fields were recomputed from the stored PDFs; hashes were re-verified.

- 005481-00577-20170801: signalWordOnLabel None -> 'WARNING'
- 005785-00022-20260817: signalWordOnLabel None -> 'DANGER'
- 011220-00039-20221202: signalWordOnLabel None -> 'DANGER'

Labels with DANGER or WARNING on the label after refresh: 15.
