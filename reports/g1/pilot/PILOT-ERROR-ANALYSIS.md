# Pilot error analysis (machine measurements)

**Provenance.** Computed from the frozen PDFs and the extracted guide English with **no human gold**. The unit is the PARSER's statement inside a guide-covered section.
Parser misses are therefore NOT in these denominators, swept-in non-safety text may inflate them, and nothing here is a G1 value.

## Categories

| Category | Meaning | Failure is mostly |
|---|---|---|
| EXACT | statement words equal a guide phrase that has a clean pair (case, quotes, punctuation ignored) | none: matchable once the pair is verified |
| EXACT_UNUSABLE_PAIR | equal to a guide phrase whose English/Spanish pairing is flagged | guide extraction: a human must resolve the pair |
| STREAM_COVERED | not equal to one phrase, but every word lies inside exact guide phrases once statement boundaries are ignored | segmentation: a better segmenter or span rule could match it |
| PARTIAL | part of the statement lies inside exact guide phrases, the rest does not | the label says more than the guide does |
| NEAR_VARIANT | Jaccard >= 0.70 to the closest guide phrase, different wording | wording: needs fuzzy matching or a human (forbidden) |
| RELATED | Jaccard 0.40-0.70 | wording or different content |
| NO_COUNTERPART | Jaccard < 0.40 | genuine absence from the guide (product-specific text) |

## Statements by category

| Scope | Statements | EXACT | EXACT_UNUSABLE_PAIR | STREAM_COVERED | PARTIAL | NEAR_VARIANT | RELATED | NO_COUNTERPART |
|---|---|---|---|---|---|---|---|---|
| **All 3 labels, all covered sections** | 405 | 63 | 7 | 16 | 5 | 35 | 44 | 235 |
| **All 3 labels, core sections** | 213 | 57 | 0 | 7 | 5 | 15 | 26 | 103 |
| `000100-01295-20250703` all sections | 111 | 23 | 2 | 8 | 2 | 13 | 15 | 48 |
| `089432-00001-20250821` all sections | 214 | 27 | 5 | 6 | 3 | 15 | 17 | 141 |
| `042750-00157-20250303` all sections | 80 | 13 | 0 | 2 | 0 | 7 | 12 | 46 |
| `000100-01295-20250703` core sections | 59 | 21 | 0 | 5 | 2 | 6 | 6 | 19 |
| `089432-00001-20250821` core sections | 109 | 24 | 0 | 2 | 3 | 6 | 11 | 63 |
| `042750-00157-20250303` core sections | 45 | 12 | 0 | 0 | 0 | 3 | 9 | 21 |

Core sections = SIGNAL, KOOROC, FIRST_AID, PRECAUTIONARY, PPE (least exposed to non-safety text being swept into a section).

## Ceilings (share of statements)

| Scope | A: exact only | B: A + segmentation-fixable | B2: B + flagged pairs resolved | C: + near variants (fuzzy; NOT allowed) | Engine would match if verified |
|---|---|---|---|---|---|
| **All 3 labels, all covered sections** | 15.6% | 19.5% | 21.2% | 29.9% | 18.0% |
| **All 3 labels, core sections** | 26.8% | 30.0% | 30.0% | 37.1% | 27.7% |
| `000100-01295-20250703` all sections | 20.7% | 27.9% | 29.7% | 41.4% | 21.6% |
| `089432-00001-20250821` all sections | 12.6% | 15.4% | 17.8% | 24.8% | 16.8% |
| `042750-00157-20250303` all sections | 16.2% | 18.8% | 18.8% | 27.5% | 16.2% |
| `000100-01295-20250703` core sections | 35.6% | 44.1% | 44.1% | 54.2% | 37.3% |
| `089432-00001-20250821` core sections | 22.0% | 23.9% | 23.9% | 29.4% | 22.9% |
| `042750-00157-20250303` core sections | 26.7% | 26.7% | 26.7% | 33.3% | 26.7% |

Ceiling A counts statements equal to a guide phrase with a clean pair. B adds statements wholly covered by guide phrases once boundaries are ignored. B2 also assumes humans resolve every flagged guide pair. C adds near-variant wording and is shown only to show what would NOT be allowed.

## Extraction sanity

| Label | Pages | Words extracted | Long merged tokens (>=18 letters) | x-tolerance by page |
|---|---|---|---|---|
| `000100-01295-20250703` | 61 | 14871 | 0 | {3.0: 61} |
| `089432-00001-20250821` | 50 | 21519 | 23 | {3.0: 22, 1.5: 28} |
| `042750-00157-20250303` | 12 | 3981 | 0 | {3.0: 12} |

## Where exact matches exist but the engine still would not match

2 statement(s) have a guide phrase with equal words and a usable pair, but the engine (which keeps punctuation and checks guards) rejects them if verified.
- `000100-01295-20250703` p4 [FIRST_AID] j=1.0: Contains petroleum distillate – vomiting may cause aspiration pneumonia
- `089432-00001-20250821` p3 [FIRST_AID] j=1.0: Have the product container or label with you when calling a poison control center or doctor, or going for treatment.

## Covered by guide phrases only when statement boundaries are ignored (segmentation-attributable)

- `000100-01295-20250703` p5 [PPE] j=1.0: Discard clothing and other absorbent materials that have been drenched or heavily contaminated with this product's concentrate.
- `000100-01295-20250703` p5 [PPE] j=1.0: DO NOT reuse them.
- `000100-01295-20250703` p6 [PPE] j=1.0: Users should:
- `000100-01295-20250703` p6 [PPE] j=1.0: Remove clothing/PPE immediately if pesticide gets inside.
- `089432-00001-20250821` p4 [PPE] j=1.0: Discard clothing and other absorbent materials that have been drenched or heavily contaminated with this product’s concentrate.
- `089432-00001-20250821` p4 [PPE] j=1.0: Do not reuse them.
- `089432-00001-20250821` p44 [STORAGE] j=1.0: Cleaning the container before final disposal is the responsibility of the person disposing of the container.
- `089432-00001-20250821` p44 [STORAGE] j=1.0: Cleaning before refilling is the responsibility of the refiller.
- `042750-00157-20250303` p4 [ENV] j=1.0: To protect the environment, do not allow pesticide to enter or run off into storm drains, drainage ditches, gutters or surface wat
- `042750-00157-20250303` p4 [ENV] j=1.0: Applying this product in calm weather when rain is not predicted for the next 24 hours will help to ensure that wind or rain does 

## Partly covered: the label says more than the guide does

- `000100-01295-20250703` p5 [PPE] j=0.87: a minimum of a NIOSH-approved particulate filtering facepiece respirator with any R or P filter; OR a NIOSH-approved elastomeric p
- `000100-01295-20250703` p5 [PPE] j=0.477: Mixers/loaders supporting aerial applications to wild rice at a rate of 0.04 lb ai per acre, and treating 1200 acres (or more) per
- `089432-00001-20250821` p4 [PPE] j=0.533: Other handlers (other than mixers and loaders): NIOSH-approved particulate filtering facepiece respirator with any R or P filter; 
- `089432-00001-20250821` p4 [PPE] j=0.525: Applicators: When applying to 80 acres or less in a 24-hour period, if not using an enclosed cab, applicators must wear a minimum 
- `089432-00001-20250821` p4 [PPE] j=0.667: NIOSH-approved particulate filtering facepiece respirator with any R or P filter; OR a NIOSH-approved elastomeric particulate resp

## Wording variants of a guide phrase (not matchable without fuzzy matching)

- `000100-01295-20250703` p3 [RUP] j=0.75: RESTRICTED USE PESTICIDE | nearest guide English `STGPL2-6.2-001`: RESTRICTED USE PESTICIDE (RUP)
- `000100-01295-20250703` p4 [FIRST_AID] j=0.778: Do not give any liquid to the person. | nearest guide English `STGPL2-6.5.3-008`: - Do not give any liquid to the patient.
- `000100-01295-20250703` p4 [FIRST_AID] j=0.875: Do not induce vomiting unless told to do so by the poison control center or doctor. | nearest guide English `STGPL2-6.5.3-006`: - Do not induce vomiting unless told to do so by a poison control center or doctor.
- `000100-01295-20250703` p4 [FIRST_AID] j=0.867: Remove contact lenses, if present, after the first 5 minutes, then continue rinsing eye. | nearest guide English `STGPL2-6.5.6-003`: - Remove contact lenses, if present, after the first 5 minutes, then continue rinsing [eye/eyes].
- `089432-00001-20250821` p2 [RUP] j=0.75: RESTRICTED USE PESTICIDE | nearest guide English `STGPL2-6.2-001`: RESTRICTED USE PESTICIDE (RUP)
- `089432-00001-20250821` p2 [FIRST_AID] j=0.933: Do not induce vomiting unless told to by a poison control center or doctor. | nearest guide English `STGPL2-6.5.3-006`: - Do not induce vomiting unless told to do so by a poison control center or doctor.
- `089432-00001-20250821` p3 [FIRST_AID] j=0.909: Call a poison control center or doctor for further treatment advice. | nearest guide English `STGPL2-6.5.4-004`: - Call a poison control center or doctor for treatment advice.
- `089432-00001-20250821` p3 [FIRST_AID] j=0.867: Remove contact lenses, if present, after the first 5 minutes, then continue rinsing eye. | nearest guide English `STGPL2-6.5.6-003`: - Remove contact lenses, if present, after the first 5 minutes, then continue rinsing [eye/eyes].
- `042750-00157-20250303` p3 [RUP] j=0.75: RESTRICTED USE PESTICIDE | nearest guide English `STGPL2-6.2-001`: RESTRICTED USE PESTICIDE (RUP)
- `042750-00157-20250303` p3 [FIRST_AID] j=0.733: Hold eye open and rinse slowly and gently with water for 15 to 20 minutes. | nearest guide English `STGPL2-6.5.6-002`: - Hold eye open and rinse slowly and gently with water for 15-20 minutes.
- `042750-00157-20250303` p3 [FIRST_AID] j=0.867: Remove contact lenses, if present, after the first 5 minutes, then continue rinsing eye. | nearest guide English `STGPL2-6.5.6-003`: - Remove contact lenses, if present, after the first 5 minutes, then continue rinsing [eye/eyes].
- `042750-00157-20250303` p4 [PRECAUTIONARY] j=0.762: Wash thoroughly with soap and water after handling and before eating, drinking, chewing gum, or using tobacco. | nearest guide English `STGPL2-6.6.2-001`: Fatal if swallowed. Wash thoroughly with soap and water after handling and before eating, drinking, chewing gu

## No guide phrase at all (genuine coverage gap)

- `000100-01295-20250703` p4 [FIRST_AID] j=0.231: NOTE TO PHYSICIAN
- `000100-01295-20250703` p4 [FIRST_AID] j=0.04: SYNGENTA HOTLINE NUMBER
- `000100-01295-20250703` p4 [FIRST_AID] j=0.136: For 24-Hour Medical Emergency Assistance (Human or Animal) Or Chemical Emergency Assistance (Spill, Leak, Fire or Accident) Call 1
- `000100-01295-20250703` p4 [SIGNAL] j=0.0: WARNING/AVISO
- `089432-00001-20250821` p2 [RUP] j=0.239: DUE TO ACUTE TOXICITY TO BE USED BY CERTIFIED APPLICATORS ONLY - NOT TO BE USED BY UNCERTIFIED PERSONS WORKING UNDER THE SUPERVISI
- `089432-00001-20250821` p2 [SIGNAL] j=0.0: DANGER/PELIGRO
- `089432-00001-20250821` p2 [FIRST_AID] j=0.143: Contains Paraquat, a Bipyridylium Herbicide
- `089432-00001-20250821` p2 [FIRST_AID] j=0.111: SPEED IS ESSENTIAL.
- `042750-00157-20250303` p3 [FIRST_AID] j=0.118: In case of emergency call CHEMTREC toll free at 1-800-424-9300.
- `042750-00157-20250303` p3 [FIRST_AID] j=0.167: Note To Physician: No specific antidote is available.
- `042750-00157-20250303` p3 [FIRST_AID] j=0.222: Treat the patient symptomatically.
- `042750-00157-20250303` p3 [FIRST_AID] j=0.158: This product contains a pyrethroid.

## By section (all 3 labels pooled)

| Section | Statements | EXACT | NEAR_VARIANT | NO_COUNTERPART |
|---|---|---|---|---|
| ENV | 19 | 0 | 4 | 7 |
| FIRST_AID | 94 | 28 | 10 | 55 |
| KOOROC | 3 | 3 | 0 | 0 |
| PHYSCHEM | 8 | 0 | 0 | 8 |
| PPE | 78 | 17 | 1 | 30 |
| PRECAUTIONARY | 33 | 7 | 4 | 16 |
| RUP | 7 | 0 | 5 | 1 |
| SIGNAL | 5 | 2 | 0 | 2 |
| STORAGE | 158 | 6 | 11 | 116 |
