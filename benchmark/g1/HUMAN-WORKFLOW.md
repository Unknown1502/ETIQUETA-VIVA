# G1 human workflow: what people must do

**G1 is INCOMPLETE.** The tooling is built and tested. Everything below needs a person. Nothing has been done on a person's behalf.
Run `python benchmark/g1/validate.py` at any time to see exactly what is still outstanding. Reports: `reports/g1/`.

## Pilot first (optional but recommended): three labels

`reports/g1/pilot/` holds a feasibility pilot. It is not a G1 benchmark. The machine analysis there already suggests the 60% gate is out of reach
(`PILOT-DECISION.md`). A person can confirm or refute that cheaply, using the SAME packages the full G1 uses, so no work is wasted:

| Step | Who | What | Estimate (proposed rate) |
|---|---|---|---|
| P1 | Annotator A | Annotate the 3 pilot labels from the original PDFs: `000100-01295-20250703`, `089432-00001-20250821`, `042750-00157-20250303`; submit with `--attest` | 4-6 h |
| P2 | Reviewer B (different person, must not see A's work) | Independently annotate `042750-00157-20250303` | ~1 h |
| P3 | ES/SAF reviewer | Verify the 54 candidate guide entries in `reports/g1/pilot/PILOT-GUIDE-VERIFICATION.csv` against the guide PDF; import with `annotate.py guide-import` | 1-2 h |
| P4 | Adjudicator | Resolve `gold/adjudication.csv` rows for the pilot label | small |
| P5 | anyone | `python benchmark/g1/pilot_report.py`: computes the human-dependent metrics A-I and the agreement | minutes |
| P6 | Auditor (not the matcher author) | Only if P3 verified entries produced accepted matches: `audit.py export` / `import` | 0.5 h |

Until P1-P3 exist, `PILOT-COVERAGE.json` says `humanDependent.status = PENDING` and every human-dependent number is null.

## Work packages

| # | Who | Work | Size | Where | Done when |
|---|---|---|---|---|---|
| H1 | PO | Review the frozen corpus and selection; record the DEC-001 confirmation of the 60% threshold | 1 h | `corpus/selection-log.md`, `docs/20` DEC-001 | PO has signed off in docs/20 |
| H2 | ES-reviewer / SAF-reviewer | Verify the 209 cleanly paired guide entries | ~3-5 h | `data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv` | every row has a verdict, then `annotate.py guide-import` |
| H3 | ES-reviewer / SAF-reviewer | Resolve the 55 flagged entries (verify with a PDF-checked override, or reject) | ~2 h | `...-flagged.csv` | every row has a verdict |
| H4 | Annotator A | Annotate all 20 labels from the original PDFs: 646 PDF pages, `pages.csv` + `statements.csv` + `label_review.csv` each | **10-15 h** (docs/16 estimate; 1,000+ statements expected) | `annotation/reviewer-a/<label>/` | 20 packages submitted with `--attest` |
| H5 | Reviewer B (a different person) | Independently annotate the 4 selected labels (61 + 37 + 18 + 50 = 166 pages), more if A's eligible statements are not >= 20% covered | ~3-5 h | `annotation/reviewer-b/<label>/` | 4+ packages submitted with `--attest` |
| H6 | Adjudicator / PO | Resolve every row of `gold/adjudication.csv` | depends on disagreements | `gold/adjudication.csv` | every row has a decision |
| H7 | Auditor (not the matcher author) | After the final run: judge every accepted match | 2-4 h | `audit/audit-worksheet.csv` | every row has a verdict, then `audit.py import` |
| H8 | PO | Review the final report and publish the decision; update README/docs/20 | 1 h | `reports/g1/FINAL-G1-REPORT.md` | recorded |

H2 and H3 can run in parallel with H4. H5 must not see H4's work. H7 can only start after H2-H6 are finished and `run.py` has been re-run.

## Order of commands

```
# one-off, already done by the tooling (safe to re-run)
python benchmark/g1/freeze.py check --seed          # corpus integrity + seeded order re-derived
python benchmark/g1/annotate.py packages reviewer-a
python benchmark/g1/annotate.py packages reviewer-b
python benchmark/g1/annotate.py guide-export

# H2/H3, after filling the CSV sheets
python benchmark/g1/annotate.py guide-import data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv

# H4/H5, per label
python benchmark/g1/annotate.py check  reviewer-a <labelFileId>
python benchmark/g1/annotate.py submit reviewer-a <labelFileId> --attest

# H6, after A and B have both submitted
python benchmark/g1/annotate.py adjudication-sheet
python benchmark/g1/annotate.py agreement
python benchmark/g1/annotate.py import

# check, then run
python benchmark/g1/validate.py                     # exit 0 only when ALL required human work is done
python benchmark/g1/run.py                          # writes reports/g1/FINAL-G1-*.md/.json
python benchmark/g1/audit.py export                 # H7
python benchmark/g1/audit.py import
python benchmark/g1/run.py                          # final run with the audit
```

## Reviewer B's labels (documented, seeded, stratified)
`review/reviewer-b-selection.json`. Seed 20261126. Greedy cover of signal word, size, first-aid table and the known-hard cases, using manifest metadata only.
Extension order if the 20% statement share is not reached: see the same file.

## What the machine will never do
Mark a guide entry VERIFIED. Write or pre-fill a gold row. Decide an adjudication. Write an audit verdict. Record PASS.
If the final run finds zero accepted matches, the decision is NO-GO (coverage 0%), not a pass and not evidence of safety.

## Risk you should know about before starting
Two independent machine diagnostics point the same way. The first found about 12% of segmented statements would match even if every unverified pairing were verified. The pilot's stricter, segmentation-independent analysis puts the most generous pooled ceiling at about 30% (core sections) or 21% (all covered sections), and about 58% even under an impossible best-case denominator (`reports/g1/pilot/PILOT-DECISION.md`). These cannot count parser misses and use parser denominators, so they are not G1 values. They do suggest the 60% gate will fail on genuine guide coverage rather than parsing. Do the pilot (P1-P3, about 6-9 h) before committing to the full annotation (an estimated 34-49 h at the project's own proposed rates). That is a PO decision; the protocol does not allow shortcuts for the gate itself.
