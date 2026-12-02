# Guide verification sheets

Two spreadsheets, same columns. **Every reviewer column is blank. Nothing here is verified.**

| File | Contents |
|---|---|
| `guide-verification-clean.csv` | Entries whose English and Spanish quotes paired cleanly by position. Still unverified. |
| `guide-verification-flagged.csv` | Entries with an extraction/pairing flag (count mismatch, misalignment, page split, unpaired). Never indexable until a person confirms them. |

## For each row, with the guide PDF open at `pdf_page`
1. Check that `english_phrase` and `spanish_phrase` equal the PDF exactly, and that they are the *same row* of the table (not neighbours).
2. Check every numeral in the English appears in the Spanish. Check a negation in the English has a negation in the Spanish. The `auto_check_*` columns are only hints.
3. Fill `reviewer_verdict` = `VERIFIED` or `REJECTED`, `reviewer_role` = `ES-reviewer` or `SAF-reviewer`, `reviewed_on` = `YYYY-MM-DD`.
4. Flagged rows: you may verify only if you confirmed the pairing against the PDF. Then set `pairing_override_confirmed` = `YES` and describe the check in `reviewer_notes`.
5. Leave a row blank to leave it unreviewed. Do **not** edit the phrase or hash columns: edited or stale rows are refused.

Template candidates are never matched, whatever the verdict.

## Record the decisions
`python benchmark/g1/annotate.py guide-import data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv`

Decisions go into `../verification.json` (append-only) and are re-applied on every guide rebuild only while the extracted text is unchanged.
Nothing is verified unless a person typed it into these sheets.
