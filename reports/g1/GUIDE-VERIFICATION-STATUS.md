# Guide verification status

Guide: STGPL 2nd edition (Dec 2024), source SHA-256 `03af262306614784…`.
Only entries a person has marked VERIFIED can be accepted by the matching engine. Nothing is verified automatically.

| | Entries | VERIFIED | REJECTED | NEEDS_MANUAL |
|---|---|---|---|---|
| All | 264 | 0 | 0 | 264 |
| Cleanly paired (`guide-verification-clean.csv`) | 209 | 0 | 0 | 209 |
| Flagged (`guide-verification-flagged.csv`) | 55 | 0 | 0 | 55 |

- Entries the strict matcher can use now (VERIFIED, both sides present, not a template): **0**
- Decision records on file: 0. Flagged entries verified with an explicit pairing override: 0.
- Decisions invalidated because the extracted text changed: 0.
- Template candidates (never matched; need a DEC-008 rule): 1.

## By guide section

| Section | Entries | VERIFIED | REJECTED | NEEDS_MANUAL |
|---|---|---|---|---|
| 6.1 | 1 | 0 | 0 | 1 |
| 6.2 | 11 | 0 | 0 | 11 |
| 6.3 | 6 | 0 | 0 | 6 |
| 6.4 | 5 | 0 | 0 | 5 |
| 6.5 | 34 | 0 | 0 | 34 |
| 6.6 | 22 | 0 | 0 | 22 |
| 6.7 | 77 | 0 | 0 | 77 |
| 6.8 | 17 | 0 | 0 | 17 |
| 6.9 | 9 | 0 | 0 | 9 |
| 6.10 | 82 | 0 | 0 | 82 |

## Entries gold relies on

Status: **PENDING**. no guide entries are referenced yet; gold is not complete for every label, so this cannot be judged final


## What is outstanding

- 264 entries have no human decision.
- Flagged entries stay unusable until a reviewer confirms the pairing against the PDF or rejects them.
- Reviewers: ES-reviewer and/or SAF-reviewer, using the CSV sheets in `data/guide/STGPL-2e-2024-12/verification/`.

