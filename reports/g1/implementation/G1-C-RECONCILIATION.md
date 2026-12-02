# G1-C Final Metric Reconciliation

**Purpose:** Resolve the three reporting inconsistencies identified after G1-C.  
**Method:** Inspection of `reports/g1/implementation/seg-v2/results.json` and `proposed-matches.jsonl` directly — no arithmetic assumptions, no code changes.

---

## 1. Record classification — exhaustive partition

### The inconsistency

The G1-C report stated v2 totals of 4,023 statements + 32 UNPARSED + 1,370 OUT_OF_SCOPE + 2,653 eligible = 4,055, not 4,023.

### The source of the error

`totals.statements = 4,023` **counts only text-layer statement records**. UNPARSED records are a separate record type produced for unreadable pages. They are not included in `totals.statements`. The G1-C report incorrectly added UNPARSED and statements together as if they were the same counter.

### Corrected exhaustive partition

There are two disjoint record populations:

**Population A — text-layer statements (`totals.statements = 4,023`):**

| Status class | Count | Description |
|---|---|---|
| Eligible-section (covered) | 2,653 | In SIGNAL/KOOROC/RUP/MISUSE/FIRST_AID/PRECAUTIONARY/PPE/ENV/PHYSCHEM/STORAGE |
| — of which: proposed HYPOTHETICAL_* | 430 | Hypothetical unverified matches (sub-count of covered) |
| — of which: UNMATCHED_NO_ENTRY | 2,161 | No Guide key found |
| — of which: UNMATCHED_PARTIAL | 62 | Entry key is a substring; rejected |
| — of which: UNMATCHED_AMBIGUOUS | 0 | |
| — of which: UNMATCHED_GUARD_FAILED | 0 | |
| Out-of-scope (AG_USE/DIRECTIONS/etc.) | 1,370 | OUT_OF_GUIDE_SCOPE |
| **Text-layer total** | **4,023** | 2,653 + 1,370 |

**Population B — UNPARSED records (`totals.unparsedRecords = 32`):**

| Status | Count | Description |
|---|---|---|
| UNPARSED (GLYPH_IDS) | 31 | Pages 3–33 of label 000279-03380-20260629 (cid ratio 0.67–0.94) |
| UNPARSED (NO_TEXT) | 1 | Page 20 of label 000264-00840-20191007 (2 chars) |
| **UNPARSED total** | **32** | One record per unreadable page; not counted in `statements` |

**Combined:**

| Population | Count |
|---|---|
| Text-layer statements | 4,023 |
| UNPARSED records | 32 |
| **Total unique records** | **4,055** |

**Proof of partition:** The per-label data sums confirm:
- Sum of `lbl.statements` across 20 labels = **4,023** ✓
- Sum of `lbl.unparsedRecords` across 20 labels = **32** ✓
- For every label: `lbl.statements = lbl.coveredStatements + (lbl.statements - lbl.coveredStatements)` — no gaps
- For every label: `lbl.coveredStatements = lbl.proposedMatches + lbl.unmatchedNoEntry + lbl.unmatchedPartial + lbl.ambiguous + lbl.guardFailed` — sum of sub-statuses **equals** covered total (discrepancy = 0)

UNPARSED records are **exclusive** of and **separate** from text-layer statements. They do not overlap with OUT_OF_SCOPE. The two populations are disjoint by construction: UNPARSED is emitted for pages that produced no text-layer statements.

---

## 2. Proposed-match count — 405 vs 430

### Both numbers are correct; they count different things

Verified from `proposed-matches.jsonl` (405 records) and `results.json` `methodBreakdown`:

| Metric | Value | Definition |
|---|---|---|
| **Result objects** | **405** | Distinct match result records in `proposed-matches.jsonl`; each SPAN result is one object |
| **Statement IDs covered** | **430** | Total `statementIds` entries across those 405 records |
| EXACT result objects | 380 | Each covers exactly 1 statement |
| EXACT_SPAN result objects | 25 | Each covers exactly 2 statements |
| Statements in EXACT results | 380 | 380 × 1 |
| Statements in EXACT_SPAN results | 50 | 25 × 2 |
| **380 + 50 = 430 statements; 380 + 25 = 405 result objects** | | |

The `methodBreakdown` field in `results.json` reads:
```json
{"HYPOTHETICAL_EXACT": 380, "HYPOTHETICAL_EXACT_SPAN": 50}
```
These are **statement counts** (50 span-statements across 25 span result objects), which sum to 430.

### Which number to use where

| Context | Correct number | Reason |
|---|---|---|
| "How many statements have a proposed match?" | **430** | Each statement in a span is a potential match candidate |
| "How many distinct match results exist?" | **405** | A SPAN match is one result covering both statements together |
| Machine share numerator (docs/16 §5 analogy) | **430** | The share measures statement coverage, as stated in `machineShareDefinition` |
| Provenance records to audit | **405** | One provenance record per result object |

**G1-B said "405 proposed match results"** — this was the result-object count.  
**G1-C said "430 proposed match statements"** — this was the statement count.  
Neither was wrong. The G1-C report should have stated both and distinguished them.

### Corpus and matcher identity

| Item | Value |
|---|---|
| Corpus manifest SHA-256 (in v2 inputs) | `1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149` |
| Corpus manifest SHA-256 (actual file) | `1246d237a14d4270a21c0d9ab601eda62faf985e681985af7ccfa87c39bad149` |
| Match: | **YES** — same corpus |
| Guide PDF SHA-256 (pinned) | `03af262306614784e5a81f45cfd1e672994c2e0c229e7822da52f24183be3335` |
| Matcher version | `ev_pipeline.match 0.1.0` |
| Segmentation rules | `seg-v2` |
| All 405 candidate records | `candidateStatus: "PROPOSED_UNVERIFIED"` |
| Failing guards among 405 | **0** |
| `provenanceMissing` among 405 | **0** |

The G1-B diagnostic run and the G1-C seg-v2 run used the same frozen corpus and the same matcher version. The difference in the count reported (405 result objects vs 430 statement count) is purely a measurement-definition difference, not a code or corpus change.

### Historical records preserved

Both artifacts are on disk and unchanged:
- `reports/g1/implementation/seg-v2/proposed-matches.jsonl` — 405 provenance records (SHA-256: derived from file)
- `reports/g1/implementation/seg-v2/results.json` — machine diagnostic (SHA-256: `0ea306d3295337a5523806f1d553554b6eaaa7421c728650303b2c19c6b1fe0c`)
- `reports/g1/implementation/baseline/results/g1-results.json` — G1-A baseline (SHA-256: `4bb19901a4766181a34cf36a762cb4acdf2edf1b58e662ccfd2a7a5e967be745`)
- `benchmark/g1/results/g1-results.json` — official gate result (SHA-256 preserved, decision: INCOMPLETE)

---

## 3. Coverage — corrected table

### Corrected classification table

| # | Measurement | Value | Denominator |
|---|---|---|---|
| 1 | Total text-layer statement records | 4,023 | — |
| 2 | UNPARSED records (separate population) | 32 | — |
| 3 | Total unique records | 4,055 | — |
| 4 | OUT_OF_SCOPE records (AG_USE/DIRECTIONS) | 1,370 | — |
| 5 | Eligible-section statements | 2,653 | — |
| 6 | Proposed match **result objects** (HYPOTHETICAL_*) | **405** | — |
| 7 | Proposed match **statements** (statement IDs covered) | **430** | — |
| 8 | — of which: EXACT result objects | 380 | — |
| 9 | — of which: EXACT_SPAN result objects (each 2 stmts) | 25 | — |
| 10 | Statements equal a FLAGGED-pairing entry (excluded) | 25 | — |
| 11 | Machine share (diagnostic, not coverage) | 16.2% | 430 / 2,653 eligible |
| 12 | Human-verified Guide entries | **0** | 264 total |
| 13 | Human-accepted gold annotations | **0** | 20 labels not annotated |
| 14 | MATCHED_* (strictly accepted) results | **0** | — |
| 15 | **Coverage (G1 gate metric, docs/16 §5)** | **NOT COMPUTABLE** | Requires gold |

### Distinctions

**Proposed machine matches (rows 6–10):** Diagnostic ceiling estimates. All 405 result objects carry `candidateStatus: "PROPOSED_UNVERIFIED"`. No result carries `es_text`. No result enters a worker package. Machine code, not human judgement.

**Human-verified Guide matches (row 12):** Zero. All 264 Guide entries remain at `NEEDS_MANUAL`. No entry has been set to VERIFIED by a human reviewer.

**Human-approved gold annotations (row 13):** Zero. No gold files exist. No reviewer has submitted.

**Actual benchmark coverage (row 15):** NOT COMPUTABLE. The G1 gate metric requires the gold-eligible denominator (human-identified eligible statements, including parser misses) and the numerator (accepted matches with correct ES matching the gold). Neither is available.

**Machine share (row 11) is not coverage.** It uses the parser's denominator (not gold-eligible total), counts hypothetical unverified results (not human-accepted gold matches), and excludes parser misses from the denominator. It is a diagnostic tool for assessing Guide utility before human work begins.

---

## 4. Historical comparison with G1-B

| Metric | G1-B report stated | Correct value | Notes |
|---|---|---|---|
| "405 proposed matches" | 405 result objects | **405 result objects, 430 statements** | Both correct with their definition |
| "16.2% machine share" | 430/2,653 | **16.2%** | Correct; numerator is statements |
| "4,023 statements" | 4,023 | **4,023 text-layer statements** | Correct; UNPARSED is separate |
| "32 UNPARSED records" | 32 | **32** | Correct |
| "2,653 covered statements" | 2,653 | **2,653** | Correct |
| "1,370 OUT_OF_SCOPE" | 1,370 | **1,370** | Correct |
| "Total = 4,055" | Not stated explicitly | **4,055 = 4,023 + 32** | The error was adding these to get one claimed total of 4,023 |

The G1-C report made one claim error: it listed 4,023 as the "total records" while also listing UNPARSED as a separate 32, then summed them to get 4,055 but labelled it 4,023. The actual numbers were and remain correct. The error was in labelling `totals.statements` as "total records" instead of "text-layer statement records".

---

## 5. Confirmation

- Frozen corpus: **unchanged**. Manifest SHA-256 `1246d237...` matches between v2 inputs and the actual file.
- Guide entries: **unchanged**. 0 of 264 verified.
- Matcher implementation: **unchanged**. `ev_pipeline.match 0.1.0`.
- Safety rules: **unchanged**.
- G1 threshold: **unchanged**. 60% (DEC-001).
- G1-C test results: **unchanged**. 859 passed, 1 skipped.
- Reviewer fields: **not touched**.
- Both historical reports (`proposed-matches.jsonl`, `results.json`, `baseline/results/`) are on disk and unmodified.

**G1 decision: INCOMPLETE.** Coverage is NOT COMPUTABLE. No human work has been completed. This reconciliation changes no artifact, no code, and no gate status.

---

*G1-C reconciliation complete. Awaiting instruction for G1-D.*
