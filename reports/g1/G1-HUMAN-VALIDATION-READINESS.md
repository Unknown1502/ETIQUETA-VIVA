# G1 Human-Validation Readiness and Governance Closure

**G1 decision: INCOMPLETE (unchanged).** No benchmark run was performed for this report. No reviewer field, approval, gold annotation, verification or gate status was created or altered.

Sources read: `docs/20-open-decisions-and-risks.md` (verbatim decision text), `benchmark/g1/HUMAN-WORKFLOW.md`, `benchmark/g1/ANNOTATION-GUIDE.md`, `benchmark/g1/review/reviewer-b-selection.json`, `pipeline/ev_pipeline/guide/verify.py`, `pipeline/ev_pipeline/translate/workflow.py`, `reports/g1/pilot/PILOT-DECISION.md`, `docs/architecture/ADR-002-VERIFIED-SPANISH-SOURCES.md`, G1-A–G1-E reports.

---

## 1. Governance decision brief

### DEC-001 — G1 coverage threshold and aggregation

- **Existing decision text (docs/20, verbatim substance):** Options (a) 60% micro-avg, (b) 60% micro + per-label floor, (c) other. Recommendation: "(a) as the gate; report per-label and CI as diagnostics. Never lower after seeing results without a recorded PO decision". Status: **PROPOSED (not confirmed)**; "the benchmark applies option (a) with threshold 0.60. Status 2026: G1 decision is INCOMPLETE, not PASS. The threshold has not been changed." Owner: **PO**. Release impact: blocks Guide worker publication and Guide coverage/error claims.
- **Current status:** PROPOSED. The machine applies 0.60 micro-averaged, but no human has confirmed the threshold.
- **Exact missing approval:** A recorded PO decision in docs/20 moving DEC-001 from PROPOSED to DECIDED, confirming option (a) (or choosing (b)/(c)) with a date and the decision-maker named by role.
- **Available evidence:**
  - G1 machine diagnostic: 16.2% proposed-match share on the parser denominator (not coverage).
  - Pilot machine analysis (segmentation-independent, 3 labels): most generous pooled ceiling **30.0%** (core sections, ceiling B2); pooled all-sections 21.2%; even an impossible best-case denominator stays ≤ 58.2%. **NOT SUPPORTIVE** of reaching 60%.
  - G1-E final run: coverage NOT COMPUTABLE; 0 verified guide entries; 0 accepted matches.
- **Consequences for benchmark acceptance:** G1 cannot be recorded PASS or NO_GO(coverage) with authority until the threshold is confirmed. If the PO confirms 60% and the human ceiling lands near the pilot's ~30%, the gate will fail on coverage — a NO_GO is then the honest outcome, with the attainable-ceiling analysis required by docs/16 §9. Lowering the threshold after seeing results requires an explicit recorded PO decision (the register already forbids doing it silently).
- **Decision required from PO:** Confirm, modify, or re-scope the 60% micro-averaged threshold, recorded in docs/20 DEC-001.

### DEC-008 — Spanish guide limitations (template instantiation rules)

- **Existing decision text:** "Templates stay inactive until each instantiation rule is ES+SAF verified. Re-check the edition at each release." Owner: **ES + SAF**. Status: **OPEN**. Release impact: coverage ceiling.
- **Current status:** OPEN. Exactly **1** template candidate exists among the 264 entries; zero templates are active. 55 flagged non-template entries also await pairing resolution.
- **Exact missing approval:** A written instantiation rule for the single template candidate (slot types, alternative mapping, article/gender agreement, the blank/parenthetical collapse), verified by both an ES-reviewer and a SAF-reviewer, before `templateVerified` can ever be set.
- **Available evidence:** the flagged verification sheet lists the template; the matcher code enforces `templateVerified` (currently no verified template exists; `VERIFIED_GUIDE_TEMPLATE` output is disabled and rejected by the package validator).
- **Consequences:** Template matches contribute 0 to coverage. Given only 1 template candidate, the coverage impact is negligible; the open item mainly blocks completeness of the flagged-entry resolution.
- **Decision required from ES + SAF reviewers (recorded via the verification workflow):** either verify the template's instantiation rule, or reject the template entry; also resolve the 55 flagged pairings.

### Two-person audit requirement

- **Existing text (docs/16 §6):** "The auditor must not be the person who wrote the matcher code for that change (two-person rule where the team allows; if solo, state it in the report)." G1-E output notes the same.
- **Current status:** Not yet applicable (0 accepted matches exist, so nothing to audit), but the *identity constraint* is unresolved for this solo project: the matcher code was written with agent assistance under a single human owner.
- **Exact missing approval / statement:** Either a second qualified human acting as auditor, or an explicit statement in the final G1 report that the two-person rule cannot be satisfied solo, as docs/16 §6 permits.
- **Available evidence:** audit tooling exists (`benchmark/g1/audit.py export/import`, `audit/audit-worksheet.csv` format); 0 verdicts recorded.
- **Consequences:** Without accepted matches there is nothing to audit, so G1's audit-complete criterion is currently vacuously PASS. The moment human verification produces accepted matches, every one needs the human audit; a solo project must disclose the deviation.
- **Decision required from PO:** Designate the auditor (a person other than the matcher author), or record the solo deviation statement.

### Reviewer-B extension policy

- **Existing text (`reviewer-b-selection.json` + ANNOTATION-GUIDE.md §6):** Reviewer B must cover ≥ 4 labels and ≥ 20% of reviewer A's eligible statements; if fewer, add labels in `extensionOrder` (16 labels listed, seed 20261126, stratified greedy cover). "Attributes signal and firstaid_table are parser-derived and unverified; used only to spread the sample."
- **Current status:** Policy is fully specified and requires no new decision. 0 of 4 selected labels submitted. Selected: 000100-01295-20250703, 042750-00101-20050630, 000100-01615-20220401, 089432-00001-20250821 (166 pages).
- **Exact missing element:** None in policy; execution only. The 20% trigger cannot be evaluated until A submits.
- **Consequences:** The gate's reviewer-b check stays PENDING until B's submissions exist and agreement is computable.
- **Decision required:** None now. After A submits, if the 4 labels are < 20% of A's eligible statements, B extends per `extensionOrder` — mechanical, no human choice needed.

### Unreadable-page PO decision

- **Existing text (ANNOTATION-GUIDE.md §3):** page_status `UNREADABLE` "blocks completion: needs a documented PO decision". The corpus is frozen; labels cannot be swapped (docs/16 §2).
- **Current status:** 32 pages are machine-detected unreadable (31 GLYPH_IDS on 000279-03380-20260629, pages 3–33; 1 NO_TEXT on 000264-00840-20191007, page 20). The annotation packages' pages.csv rows are blank; no UNREADABLE status has been typed by a human yet.
- **Exact missing approval:** When the annotator marks pages UNREADABLE (after visual reading attempts), the PO must record what happens to those pages for the benchmark: (i) reviewer reads them visually and records statements found (the PDF renders even where the text layer is glyph-ids), (ii) the pages are excluded from the denominator with the exclusion documented, or (iii) another documented treatment. The choice affects the gold-eligible denominator.
- **Available evidence:** `reports/g1/implementation/seg-v2*/unreadable-pages.csv` (cid ratios 0.67–0.94 for the 03380 pages; the 2-char page on 00840).
- **Consequences:** Label 000279-03380 cannot complete annotation while its 31 pages are UNREADABLE without the PO decision; that alone keeps G1's a-submitted and page-status checks PENDING.
- **Decision required from PO:** The documented treatment for unreadable pages, recorded before/while annotating 000279-03380 and 000264-00840.

---

## 2. Human-review execution plan (uses only existing G1-D packets and tooling)

Recommended order follows `HUMAN-WORKFLOW.md` (pilot-first is optional but strongly advised: ~6–9 h for 3 labels before committing to the full effort).

| Step | Who | Work | Where | Estimated effort |
|---|---|---|---|---|
| 0 | PO | Record DEC-001 confirmation; decide unreadable-page treatment; designate auditor or solo-deviation statement | `docs/20`, corpus log | 1 h |
| 1 (pilot, optional) | Annotator A | Annotate 000100-01295, 089432-00001, 042750-00157; submit `--attest` | `annotation/reviewer-a/…` | 4–6 h |
| 1b (pilot) | Reviewer B | Independently annotate 042750-00157 | `annotation/reviewer-b/…` | ~1 h |
| 1c (pilot) | ES/SAF reviewer | Verify the 54 pilot candidate guide entries | `reports/g1/pilot/PILOT-GUIDE-VERIFICATION.csv` | 1–2 h |
| 2 | Annotator A | Annotate all 20 labels (646 pages); per label: `annotate.py check` then `submit --attest` | `annotation/reviewer-a/<label>/` | 10–15 h |
| 3 | ES-reviewer + SAF-reviewer | Verify 209 clean guide entries (H2) | `verification/guide-verification-clean.csv` | 3–5 h |
| 4 | ES-reviewer + SAF-reviewer | Resolve 55 flagged entries + 1 template (H3); template needs its instantiation rule first | `verification/guide-verification-flagged.csv` | ~2 h |
| 5 | Reviewer B (must not see A's work) | Annotate the 4 selected labels; extend per `extensionOrder` if < 20% | `annotation/reviewer-b/<label>/` | 3–5 h |
| 6 | Adjudicator/PO | Fill `gold/adjudication.csv` for every disagreement and AMBIGUOUS row | `gold/` | depends |
| 7 | — | `annotate.py agreement` then `import` → gold files; `validate.py` must exit 0 | tooling | minutes |
| 8 | — | `run.py` re-run with complete gold → accepted matches | `benchmark/g1/` | minutes |
| 9 | Auditor (not matcher author) | `audit.py export` → verdicts → `import` | `audit/` | 2–4 h |
| 10 | PO | Final decision recorded in the report; update README/docs/20 | — | 1 h |

Steps 3–4 run in parallel with step 2. Steps 2 and 5 must be independent until submission.

**Review of the 405 proposed result objects (430 statement occurrences):** these are *context*, not a work package. The reviewers use `reports/g1/d/labels/<label>/machine-candidates.csv` while annotating (machine candidates are marked PROPOSED_UNVERIFIED with guard results), and the guide-context CSV shows which entries the corpus proposes. Every accept/reject decision is made against the PDF and the guide, never against the machine output. Rejected machine candidates are recorded in `notes` on the statement row — this feeds defect analysis.

---

## 3. Reviewer qualifications and unresolved requirements

What the governance actually specifies:

| Role | Source of the requirement | What is specified | What is missing |
|---|---|---|---|
| ES-reviewer | docs/20 owner legend: "ES (native Spanish reviewer)"; `verify.py` ROLES accepts only the role string | Role name, not a person; verifies guide EN/ES equality against the PDF | **No written qualification criteria** (e.g. native fluency level, familiarity with pesticide terminology). NFR-013 requires a native speaker only for UI chrome, not guide verification |
| SAF-reviewer | docs/20 owner legend: "SAF (safety reviewer)" | Role name; shares guide verification; co-owns DEC-008 | **No written qualification criteria** |
| Annotator A / Reviewer B | ANNOTATION-GUIDE.md §1, attestation text | Must read the original PDFs, type rows themselves, not see the other reviewer's work; B must be a different person | Who may serve (bilingual? domain knowledge?) is **not defined anywhere** |
| Adjudicator / PO | ANNOTATION-GUIDE.md §1 | Resolves disagreements; roles `adjudicator` or `PO` | Qualifications not defined |
| Auditor | docs/16 §6 | Must not be the matcher author | Qualifications not defined; solo-project deviation statement not yet made |
| Translator/approver (human-translation pathway) | `translate/workflow.py` | `translator_qualification` and `reviewer_qualification` are recorded fields supplied by humans; 2 distinct people minimum | The *content* of a valid qualification is decided by the humans involved, recorded verbatim; ADR-002 forbids agents inventing it |

**Blocker (reported, not invented):** the project records reviewer *roles* and *separation-of-duties* rules, but no document defines what qualifies a person to hold the ES-reviewer, SAF-reviewer, annotator or auditor role. Until the PO defines and records qualification criteria (or accepts the role legend as sufficient), reviewer identity fitness is an open governance item. It does not block starting the work — the role strings are what the tooling enforces — but it is a disclosure item for the final report.

---

## 4. Current review-packet integrity

Verified during G1-E (33 tests, `test_g1d_packets.py` + `test_g1_run.py`, all passing; no re-verification needed for this report):

- Guide verification CSVs: 209 clean + 55 flagged = 264 entries, reviewer columns all blank, all `NEEDS_MANUAL`.
- Annotation packages: 20 reviewer-A + 5 reviewer-B, statements.csv at empty baseline hashes, no SUBMISSION.json anywhere.
- G1-D context packets: 20 machine-candidates CSVs (405 records, all PROPOSED_UNVERIFIED), guide-context CSV (264 entries), manifest hashes intact.
- Frozen inputs: corpus manifest `1246d237…d149`, all 20 PDFs match, guide entries `3fd63b2e…06`, guide PDF `03af2623…335` — unchanged.
- Official G1 results byte-identical to the G1-A baseline; seg-v2-e rerun byte-identical to G1-B.
- No gold file exists; no reviewer field is filled anywhere.

---

## 5. Required human roles and responsibilities

| Role | Responsibilities (from the governing docs) |
|---|---|
| PO | DEC-001 confirmation; unreadable-page decision; auditor designation or solo-deviation statement; final G1 decision recording; corpus/selection sign-off |
| ES-reviewer (native Spanish) | Guide entry verification (clean + flagged); template instantiation rule co-verification (DEC-008) |
| SAF-reviewer | Guide entry verification; safety-critical checks (negation, numbers, PPE) on verified entries; template rule co-verification |
| Annotator A | Gold annotation of all 20 labels from the original PDFs, with attestation |
| Reviewer B (different person) | Independent annotation of ≥ 4 selected labels (≥ 20% of A's eligible statements) |
| Adjudicator | Resolve every disagreement and AMBIGUOUS row in `gold/adjudication.csv` |
| Auditor (not the matcher author) | Human verdict on every accepted match after the final run |

Minimum distinct humans if all constraints bind: PO (can also be annotator A? — no: A must differ from B only), so a 3-person minimum is feasible: PO/adjudicator/auditor + one more if PO audits (never the matcher author), Annotator A, Reviewer B; ES/SAF review can be worn by PO + one other qualified person. A solo project **cannot** satisfy reviewer-B independence, and must state the audit deviation.

---

## 6. Exact blockers preventing G1 acceptance

1. **0/264 guide entries verified** (and 0 rejected) — no Spanish can be published, no match can be accepted.
2. **0/20 gold annotations submitted** — coverage, recall, precision, ceilings: all NOT COMPUTABLE.
3. **0/646 pages with a human page status** — page-status check PENDING.
4. **0/20 human-recorded signal words** (≥ 10 must be DANGER/WARNING) — corpus-criterion check PENDING.
5. **Reviewer-B submissions: 0/4** — agreement NOT_COMPUTABLE.
6. **Adjudication: 0 rows** — cannot exist until A and B submit.
7. **DEC-001 unconfirmed** — the threshold itself is still PROPOSED; a PASS/NO_GO decision has no confirmed basis until recorded.
8. **DEC-008 open** — 1 template and 55 flagged entries unresolved.
9. **Unreadable-page PO decision unrecorded** — blocks annotation of 000279-03380 (31 pages) and 000264-00840 (1 page).
10. **Auditor not designated / solo-deviation not stated** — required once accepted matches exist.
11. **Reviewer qualification criteria undefined** — disclosure item; does not block execution, blocks defensible claims about reviewer competence.
12. **Human audit of accepted matches: 0** — vacuously complete today; becomes blocking the moment verification + gold produce accepted matches.

Plus the strategic signal the PO should weigh before authorising the full 34–49 h effort: the pilot's segmentation-independent machine analysis puts the most generous pooled ceiling at **30%** against the 60% threshold (NOT SUPPORTIVE). The pilot (P1–P3, ~6–9 h) is the cheapest way to confirm or refute that with human eyes before committing.

---

*Report complete. No benchmark was run, no reviewer field was filled, no gate status changed. G1 remains INCOMPLETE. Stopped; awaiting NEXT instruction.*
