# Pilot selection

**This is a feasibility pilot, not a G1 benchmark.** The 20-label corpus, the 60% threshold and every other G1 criterion are unchanged.

## Labels

| Role | Label | Pages | Why |
|---|---|---|---|
| Pilot 1 | `000100-01295-20250703` (Warrior II) | 61 | named by the assignment |
| Pilot 2 | `089432-00001-20250821` (Parazone 3SL) | 50 | named by the assignment; multi-column booklet |
| Pilot 3 | `042750-00157-20250303` | 12 | selected by the rule below |

## Rule for the third label (written before it was applied)

Candidates are the 18 other frozen-corpus labels. A candidate is excluded if any of these hold:

1. Its **EPA registry signal word** (PPLS `signal_word`) is one a fixed label already uses (DANGER, WARNING), so the pilot spans Danger, Warning and Caution.
2. Its **registrant** equals a fixed label's registrant.
3. It has more than **40 PDF pages**, to keep human effort bounded.

Remaining candidates: `042750-00157-20250303`, `081927-00064-20171019`. The tie is broken by shuffling the sorted ids with `random.Random(20261126)` and taking the first: **`042750-00157-20250303`**.

The rule uses only EPA PPLS metadata, the registrant and the page count. It does not use parser output, matcher output or any coverage figure.
The registry signal word is used on purpose instead of the parser-derived label signal word, which earlier proved unreliable.

### Candidate table

| Label | Registry signal | Registrant | Pages | Excluded because |
|---|---|---|---|---|
| `000100-01442-20221214` | Caution | SYNGENTA CROP PROTECTION, LLC | 38 | registrant 'SYNGENTA CROP PROTECTION, LLC' already represented |
| `000100-01615-20220401` | Warning | SYNGENTA CROP PROTECTION, LLC | 18 | registry signal word 'Warning' already represented; registrant 'SYNGENTA CROP PROTECTION, LLC' already represented |
| `000264-00840-20191007` | Warning | BAYER CROPSCIENCE, LLC | 34 | registry signal word 'Warning' already represented |
| `000279-03315-20211119` | Caution | FMC CORPORATION | 41 | 41 pages > 40 |
| `000279-03329-20211119` | Warning | FMC CORPORATION | 44 | registry signal word 'Warning' already represented; 44 pages > 40 |
| `000279-03380-20260629` | Warning | FMC CORPORATION | 33 | registry signal word 'Warning' already represented |
| `005481-00577-20170801` | Warning | AMVAC CHEMICAL CORPORATION | 8 | registry signal word 'Warning' already represented |
| `005785-00022-20260817` | Danger | LANXESS CORPORATION | 43 | registry signal word 'Danger' already represented; 43 pages > 40 |
| `011220-00039-20221202` | Danger | TRICAL, INC. | 48 | registry signal word 'Danger' already represented; 48 pages > 40 |
| `019713-00568-20210521` | Warning | DREXEL CHEMICAL COMPANY | 15 | registry signal word 'Warning' already represented |
| `034704-01078-20250709` | Warning | LOVELAND PRODUCTS, INC. | 29 | registry signal word 'Warning' already represented |
| `042750-00101-20050630` | Warning | ALBAUGH, LLC | 37 | registry signal word 'Warning' already represented |
| `042750-00157-20250303` | Caution | ALBAUGH, LLC | 12 | **eligible** |
| `062719-00370-20030313` | Warning | CORTEVA AGRISCIENCE, LLC | 18 | registry signal word 'Warning' already represented |
| `070506-00346-20240228` | Warning | UPL NA, INC. | 29 | registry signal word 'Warning' already represented |
| `081927-00064-20171019` | Caution | ALLIGARE, LLC | 18 | **eligible** |
| `087290-00035-20220824` | Danger | GENERIC CROP SCIENCE, LCC | 49 | registry signal word 'Danger' already represented; 49 pages > 40 |
| `089167-00098-20210802` | Warning | AXION AG PRODUCTS, LLC | 21 | registry signal word 'Warning' already represented |

## Independently annotated pilot label

Rule: the pilot label with the fewest PDF pages (lowest human effort); ties by id. Result: **`042750-00157-20250303`** (12 pages).
Warrior II and Parazone are also in the full-G1 reviewer-B selection, so they still need independent annotation later.

## Annotation packages (the same ones the full G1 uses, so pilot work is not wasted)

- reviewer-a 000100-01295-20250703: kept statements.csv
- reviewer-a 089432-00001-20250821: kept statements.csv
- reviewer-a 042750-00157-20250303: kept statements.csv
- reviewer-b 042750-00157-20250303: kept statements.csv

All packages are **empty**. Annotators read the original PDFs and must not use parser output (`benchmark/g1/ANNOTATION-GUIDE.md`).

