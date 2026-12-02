# G1 annotation protocol

**Status: all human work is PENDING. No gold annotation, no guide verification and no audit verdict exists. No tool or agent may create one.**

This protocol replaces the earlier JSONL-based draft. The package format is now CSV so it can be filled in a spreadsheet.

## 0. Rules that cannot be bent
1. **Read the original PDF.** Open `corpus/pdfs/{labelFileId}.pdf`. Do not use parser output, matcher output, `results/extraction-*.json`, or `slice/`. The statement list is whatever you find by reading.
2. **Do not look at the other reviewer's annotations** for a label until both of you have submitted it.
3. **Never type Spanish into annotation files.** You record English statements and guide entry IDs only.
4. A missed statement is a defect. When in doubt, record it (as `AMBIGUOUS` if you cannot decide), never skip it.
5. Do not edit anything under `corpus/`. It is frozen (`python benchmark/g1/freeze.py check`).

## 1. Roles
| Role | Does | Directory |
|---|---|---|
| Annotator A | annotates all 20 labels | `annotation/reviewer-a/{labelFileId}/` |
| Reviewer B | independently annotates the selected labels (see §6) | `annotation/reviewer-b/{labelFileId}/` |
| Adjudicator / PO | resolves every disagreement and ambiguity | `gold/adjudication.csv` |
| ES-reviewer / SAF-reviewer | verifies guide entries | `data/guide/STGPL-2e-2024-12/verification/` |
| Auditor (not the matcher author) | judges every accepted match | `audit/audit-worksheet.csv` |

## 2. Package files (one directory per label)
| File | Content |
|---|---|
| `label.json` | read-only: label id, registration number, label version (EPA accepted date), PDF path and hash, EPA source URL |
| `pages.csv` | one row per PDF page. You fill `page_status` |
| `statements.csv` | one row per statement you find. Starts empty |
| `label_review.csv` | one row: the signal word printed on the label and its page |

Page numbers are **1-based PDF page numbers**, counting the EPA acceptance-letter pages at the start.

## 3. `pages.csv`
| `page_status` | Meaning | Rule the validator enforces |
|---|---|---|
| `HAS_ELIGIBLE` | page contains at least one eligible statement | needs >= 1 `ELIGIBLE`/`AMBIGUOUS` row on that page |
| `NO_ELIGIBLE` | page read, nothing eligible (directions, marketing, tables of rates...) | no `ELIGIBLE`/`AMBIGUOUS` rows on that page |
| `EPA_LETTER` | EPA acceptance correspondence | no eligible rows |
| `UNREADABLE` | cannot be read (scan, corruption) | blocks completion: needs a documented PO decision |

Every page needs a status. A blank status means the page is unreviewed and keeps the label incomplete.

## 4. `statements.csv` columns
| Column | Values |
|---|---|
| `pdf_page` | page where the statement starts |
| `section` | `SIGNAL KOOROC RUP MISUSE FIRST_AID PRECAUTIONARY PPE ENV PHYSCHEM STORAGE` (guide-covered) or `AG_USE DIRECTIONS OTHER` (not covered) |
| `eligibility` | `ELIGIBLE`, `INELIGIBLE`, `AMBIGUOUS` |
| `english_text` | the statement exactly as printed, on one line. Fix only line breaks. Keep numbers, units, capitalisation, hyphenation inside words |
| `route` | `SWALLOWED SKIN EYES INHALED` for first-aid instructions that sit under a route, else blank |
| `list_header_row` | for a list item (PPE, bullet), the **row number** (data row, 1-based) of its header row, else blank |
| `guide_entry_id` | the guide entry whose English equals this statement, else blank |
| `match_status` | `GUIDE_EXACT`, `GUIDE_SPAN`, `NO_GUIDE_EQUIVALENT`, `NOT_APPLICABLE` |
| `reviewer_decision` | `CONFIRMED` (you are sure) or `NEEDS_ADJUDICATION` |
| `notes` | anything a later reader needs |

### What counts as ELIGIBLE
Every statement, header with content, or list item that appears in a guide-covered section: signal word, keep-out-of-reach-of-children, restricted-use statements, misuse statement, first aid, precautionary statements, PPE and engineering controls, environmental hazards, physical/chemical hazards, storage, disposal and container handling.
- Include product-specific statements with no guide entry (`NO_GUIDE_EQUIVALENT`).
- A repeated section in a booklet counts once per occurrence.
- One row per sentence. A list item is one row. A header with content (`If swallowed:`) is one row.
- A statement that runs across a page break is one row with the start page.

### What is INELIGIBLE (record it only if useful; it is optional)
Agricultural Use Requirements (REI and similar), Directions for Use, marketing, trade marks, net contents, EPA letters. Use `eligibility=INELIGIBLE`, `match_status=NOT_APPLICABLE`, no guide entry.

### AMBIGUOUS
Use it when you cannot decide eligibility or section (for example a statement that straddles a section boundary). Set `reviewer_decision=NEEDS_ADJUDICATION` and explain in `notes`. An ambiguous row blocks completion until an adjudicator resolves it.

## 5. Matching a statement to the guide
Search `data/guide/STGPL-2e-2024-12/entries.json` (or the clean/flagged CSV sheets) by English text. Record a guide entry only if the English is **the same sentence**, ignoring case, quote style, a trailing period and whitespace.
- `GUIDE_EXACT`: the statement equals one guide entry. Fill `guide_entry_id`.
- `GUIDE_SPAN`: the guide entry holds several sentences, and your rows are those consecutive sentences, in order. Give each row the same `guide_entry_id`. The validator checks that the rows together equal the entry.
- `NO_GUIDE_EQUIVALENT`: no entry has this English. The validator rejects this if an exact entry exists or if consecutive rows equal a multi-sentence entry.
- Do not choose a "close" entry. A near match is `NO_GUIDE_EQUIVALENT` with a note.
- Entries with flagged or unverified extraction may be referenced. Gold records the truth about the guide; coverage only counts entries a human verified.

## 6. Independent reviewer B
Selection: `review/reviewer-b-selection.json`, produced by `select_b.py` (seed 20261126, greedy stratified cover of signal word, label size, first-aid-table presence and the known-hard cases, using manifest metadata only). Required: at least 4 labels and at least 20% of reviewer A's eligible statements; if fewer, add labels in `extensionOrder`.
Reviewer B annotates from the PDF and the guide with an empty package, exactly like A, and must not see A's work.

## 7. Check, submit, adjudicate, import
```
python benchmark/g1/annotate.py check  reviewer-a <labelFileId>          # fix every ERROR / PENDING
python benchmark/g1/annotate.py submit reviewer-a <labelFileId> --attest  # freezes the package (hashes + attestation)
python benchmark/g1/annotate.py adjudication-sheet                        # after A and B submitted: lists disagreements
# adjudicator fills gold/adjudication.csv
python benchmark/g1/annotate.py agreement                                 # gold/agreement.json
python benchmark/g1/annotate.py import                                    # writes gold/{labelFileId}.jsonl
python benchmark/g1/validate.py                                           # completeness; exit 0 only when ALL required work is done
```
Editing a package after submission is detected and invalidates it.

## 8. Adjudication (`gold/adjudication.csv`)
One row per disagreement (boundary, page, eligibility, section, guide entry) and per `AMBIGUOUS` row. The adjudicator fills `decision` (`ACCEPT_A`, `ACCEPT_B`, `CUSTOM`), `adjudicator_role` (`adjudicator` or `PO`), `adjudicated_on`, notes; for `CUSTOM` also the `final_*` columns. Rows are never deleted. A row recorded against rows that were later changed is reported as stale.

## 9. Agreement (computed, not typed)
Statements from A and B are aligned by page and normalized text. The tool reports statement-boundary overlap (Jaccard, Dice), eligibility, section classification, guide-entry agreement and "has guide equivalent", each as raw agreement and Cohen's kappa (kappa is blank when undefined). `percentAgreement` in `gold/agreement.json` is raw agreement on `goldGuideEntryId` over statements both reviewers marked eligible.

## 10. Guide verification and audit are separate human tasks
- Guide: `data/guide/STGPL-2e-2024-12/verification/README.md`. Only `VERIFIED` entries can match.
- Audit: after a run accepts matches, `python benchmark/g1/audit.py export`, a person who is not the matcher author fills verdicts, then `audit.py import`.

## 11. Freeze rule
After the first run that includes complete gold, corpus and gold change only to fix a documented annotation error, with before/after logged in `gold/review-log.md` and reviewer approval (docs/16 §8).
