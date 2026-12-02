# G1-D Report: Human-Review Packet and Gold-Annotation Preparation

**Status:** Complete. All tests pass. G1 remains INCOMPLETE. G1-E was not started.

---

## 1. Review packet files and formats

All G1-D outputs live in `reports/g1/d/` (separate directory, protected frozen inputs untouched).

| File | Format | Contents |
|---|---|---|
| `generate_packets.py` | Python | Reproducible packet generator with protection checks (refuses to run if any frozen input changed) |
| `manifest.json` | JSON | Packet manifest: source hashes, per-label candidate counts, per-file SHA-256 |
| `REVIEWER-INSTRUCTIONS.md` | Markdown | Complete reviewer instructions (see §6) |
| `labels/{labelFileId}/machine-candidates.csv` (×20) | CSV (UTF-8 BOM) | Machine-proposed match candidates per label, all PROPOSED_UNVERIFIED |
| `guide/guide-context.csv` | CSV (UTF-8 BOM) | All 264 guide entries with auto-check results and proposed-use counts |

Pre-existing review materials (verified current, untouched):
- `data/guide/STGPL-2e-2024-12/verification/guide-verification-clean.csv` — 209 cleanly-paired entries, reviewer columns blank
- `data/guide/STGPL-2e-2024-12/verification/guide-verification-flagged.csv` — 55 flagged entries, reviewer columns blank
- `data/guide/STGPL-2e-2024-12/verification-worksheet.md` — human-readable worksheet for all 264 entries
- `benchmark/g1/annotation/reviewer-a/{labelFileId}/` (×20) — empty annotation packages (statements.csv, pages.csv, label_review.csv, label.json, README.md)
- `benchmark/g1/annotation/reviewer-b/{labelFileId}/` (×5) — reviewer-B packages
- `benchmark/g1/ANNOTATION-GUIDE.md` — annotation protocol
- `benchmark/g1/HUMAN-WORKFLOW.md` — work packages H1–H8 with estimates

## 2. Guide entries prepared: 264 / 264

The guide-context.csv covers every entry. Breakdown: 209 clean + 55 flagged (incl. templates). All rows carry: entry ID, section, PDF page, pinned source PDF SHA-256, verbatim English phrase, extraction status/flags, automatic numeral and negation checks, current verification status (all NEEDS_MANUAL), proposed corpus uses (count + label IDs), en/es SHA-256. The Spanish text itself is in the existing verification CSVs (reviewer-facing, per DATA-006) — it is NOT duplicated into the G1-D context files.

## 3. Gold-label packets prepared: 20 / 20

Every corpus label has a machine-candidates.csv. Per-label candidate counts (sum = 405 result objects):

| Label | Candidates |
|---|---|
| 000100-01295-20250703 | 23 |
| 000100-01442-20221214 | 24 |
| 000100-01615-20220401 | 6 |
| 000264-00840-20191007 | 17 |
| 000279-03315-20211119 | 23 |
| 000279-03329-20211119 | 19 |
| 000279-03380-20260629 | 0 (31 of 33 pages unreadable GLYPH_IDS; 31 UNPARSED) |
| 005481-00577-20170801 | 23 |
| 005785-00022-20260817 | 28 |
| 011220-00039-20221202 | 24 |
| 019713-00568-20210521 | 9 |
| 034704-01078-20250709 | 18 |
| 042750-00101-20050630 | 9 |
| 042750-00157-20250303 | 13 |
| 062719-00370-20030313 | 49 |
| 070506-00346-20240228 | 15 |
| 081927-00064-20171019 | 36 |
| 087290-00035-20220824 | 29 |
| 089167-00098-20210802 | 27 |
| 089432-00001-20250821 | 36 |
| **Total** | **405** |

## 4. Statement occurrences included

The 405 machine-proposed result objects cover 430 statement occurrences (380 EXACT singles + 50 statements in 25 EXACT_SPAN pairs). The gold-annotation packets themselves (statements.csv) remain empty by design: the reviewer identifies eligible statements by reading the PDF, including parser misses — the machine-candidates.csv is context only. The 32 UNPARSED records (unreadable pages) are documented in the per-label G1-B output and flagged in the instructions: the reviewer reads those pages visually and records statements found there.

## 5. Source-provenance validation results

| Check | Result |
|---|---|
| Corpus manifest SHA-256 unchanged (`1246d237…d149`) | PASS |
| Guide PDF SHA-256 unchanged (`03af262…335`) | PASS |
| All 20 frozen PDFs match recorded SHA-256 | PASS |
| Guide entries.json unmodified (0 VERIFIED) | PASS |
| Annotation packages unmodified (no SUBMISSION.json, statements.csv at empty baseline hash) | PASS |
| Every candidate row source_document_sha256 matches corpus manifest | PASS |
| Every candidate row guide_entries_sha256 consistent (`3fd63b2e…06`) | PASS |
| Manifest pdfSha256 per label matches corpus | PASS |
| Candidate counts match proposed-matches.jsonl (sum 405) | PASS |
| Reproducible generation (second run byte-identical) | PASS |

## 6. Reviewer instructions and workflow

`reports/g1/d/REVIEWER-INSTRUCTIONS.md` documents:
- Work packages H1–H7 (DEC-001 confirmation; guide verification clean/flagged; annotator A on 20 labels; reviewer B on the 5 selected labels; adjudication; audit) with per-package time estimates
- Decision-field definitions (VERIFIED/REJECTED; ELIGIBLE/INELIGIBLE/AMBIGUOUS; GUIDE_EXACT/GUIDE_SPAN/NO_GUIDE_EQUIVALENT; HAS_ELIGIBLE/NO_ELIGIBLE/EPA_LETTER/UNREADABLE)
- How to inspect original source material (open the frozen PDF; open the guide PDF at the stated page)
- How to distinguish source absence from extraction failure (NO_ELIGIBLE vs UNREADABLE with visual reading)
- How to report ambiguity (AMBIGUOUS + NEEDS_ADJUDICATION + note)
- How to flag safety-critical mismatches (number/unit/negation/PPE difference ⇒ NO_GUIDE_EQUIVALENT, never a close entry)
- How to record a rejected machine candidate (NO_GUIDE_EQUIVALEVENT + note describing why the machine's candidate is wrong)
- Explicit warning that machine-candidates.csv is context only, must never be pasted into statements.csv, and that a near match is not a match
- Governance blockers table
- Full command reference (check, submit --attest, guide-import, adjudication-sheet, agreement, import, run, audit)

## 7. Missing governance decisions (blockers before G1 PASS is possible)

1. **DEC-001** — the 60% coverage threshold is still a proposal; the PO must record the confirmation. OPEN.
2. **DEC-008** — template instantiation rules; template candidates (in the flagged sheet) cannot be verified or matched until decided. OPEN.
3. **Two-person audit rule** — the G1 audit requires a person who is not the matcher author. Solo project must state this in the report per docs/16 §6. OPEN.
4. **Reviewer B extension policy** — if reviewer B's 4 labels cover < 20% of A's eligible statements, the extension order in `review/reviewer-b-selection.json` applies. Not a blocker yet (nothing annotated).
5. **Unreadable-page PO decision** — pages marked UNREADABLE in pages.csv block submission until a PO decision is recorded (label 000279-03380-20260629 has 31 such pages; the reviewer should read them visually first).

## 8. Test results and integrity hashes

| Run | Command | Result |
|---|---|---|
| Focused G1-D | `python -m pytest pipeline/tests/test_g1d_packets.py -v` | **27 passed** (after one fix: manifest label key is `labelFileId`, not `pdffile`) |
| Full suite | `python -m pytest pipeline/tests -q` | **886 passed, 1 skipped** (859 prior + 27 new) |

Integrity hashes (from `reports/g1/d/manifest.json`):
- corpusManifestSha256: `1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149`
- guidePdfSha256: `03af262306614784e5a81f45cfd1e672994c2e0c229e7822da52f24183be3335`
- guideEntriesSha256: `3fd63b2e38d86327704194b19e4f449940b85795c46410ebd5719c9db06c9906`
- guideContextCsvSha256: recorded in manifest; regenerated byte-identical in the reproducibility test
- per-label machineCandidatesCsvSha256: recorded in manifest for all 20 labels

## 9. Actual human-reviewed entries and annotations

| Human work | Count |
|---|---|
| Guide entries verified | **0 / 264** |
| Guide entries rejected | **0** |
| Gold annotation packages submitted | **0 / 20** |
| Reviewer-B packages submitted | **0 / 5** |
| Adjudication rows | **0** |
| Audit verdicts | **0** |

All reviewer fields are blank everywhere. No approval state was fabricated. The generator script itself refuses to run (exit 2) if any protected input's hash changes, and the test suite enforces the same.

## 10. G1 gate status

**INCOMPLETE.** Human-verified guide entries: 0. Gold annotations: 0. Coverage: NOT COMPUTABLE. The 60% threshold is unchanged. Nothing in G1-D changes the gate decision; G1-D only prepares the materials a human needs.

## 11. G1-E

**Not started.** `reports/g1/e/` does not exist (enforced by `test_g1e_not_started`). Awaiting instruction.

---

*G1-D complete. Stopping. Awaiting NEXT instruction (G1-E).*
