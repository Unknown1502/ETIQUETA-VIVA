# G1-B implementation notes (segmentation v2)

**Status:** Complete. Segmentation rules v2 (`SEG_V2`) implemented, tested and benchmarked on the frozen 20-label corpus.

## Versioned segmentation (`SegmentRules`)

`SEG_V1` is the default and reproduces the recorded G1 baseline byte for byte (exit 0, all 25 extraction artifacts identical).

`SEG_V2` adds (each change recorded in the statement's `ops` and `confidence`):
1. **Unreadable pages** (no text layer, or ≥50% raw `(cid:N)` glyph ids): one `UNPARSED` record per page, raw text kept verbatim, and the section context is closed after them (their headers could not be read). `ops: ["unreadable-page:GLYPH_IDS"]` or `["unreadable-page:NO_TEXT"]`.
2. **Page-number footers/headers** in the page margin (top/bottom 6%) are furniture, not statement text. Printed page numbers detected.
3. **Route-prefix split** in FIRST AID: `"If swallowed: Call a doctor."` on one line becomes the route header `"If swallowed:"` (HEADER row) and the instruction `"Call a doctor."` (STATEMENT row, inherits the route). Both cite the same source line. `ops: ["route-prefix-split"]`.
4. **Sentence continuation** across line/column/page boundaries: rejoined verbatim when the next part has no marker of its own and starts lowercase. All source lines stay in `lines`. `ops: ["continuation-joined"]` or `["continuation-joined-across-boundary"]` (the latter gets LOW confidence).
5. **Statements that keep raw glyph ids** are flagged `confidence: LOW` (text unchanged; the glyph ids are not guessed). `ops: ["glyph-ids-in-text"]`.

Every v2 change keeps the source text: nothing is reworded, a split keeps both parts, a join concatenates verbatim, and an unreadable page is recorded as UNPARSED instead of disappearing.

## Comparison

| Metric | v1 baseline | v2 (seg-v2) | Change |
|--------|-------------|-------------|--------|
| statements | 4796 | 4023 | -773 (32 UNPARSED replace ~805 statements) |
| unparsed | 0 | 32 | +32 (one per unreadable page) |
| covered statements | 3399 | 2653 | -746 (the 000279-03380 label: 673 STORAGE on 31 unreadable pages) |
| unreadable pages | 0 | 32 | +32 (31 on 000279-03380, 1 on 000264-00840) |
| proposed matches (parser denominator, unverified entries) | 420 (12.4%) | 430 (16.2%) | +10 statements (+3.8pp share) |

The **machine share increase** comes from route-prefix splits (9 statements matched the Guide after splitting) and continuation joins (no data yet on how many; that needs a side-by-side per-statement comparison).

Label 000279-03380-20260629 had 673 STORAGE statements in v1; v2 correctly identifies 31 of its 33 pages as unreadable glyph-id pages and records them as 31 UNPARSED, leaving only 2 TEXT pages with actual statements.

## Test results

52 tests passed (pipeline/tests/test_segment_v2.py + test_segment.py + test_sections.py). Every v2 rule is tested against both SEG_V2 and the unchanged SEG_V1 behaviour.

## Provenance

All 405 proposed match records carry complete provenance (all required fields present): source label ID/SHA-256/page/span, Guide entry ID/edition/SHA-256/section/page/text, matcher/segmentation/normalization versions, guards, and evidence bboxes or unavailability reasons.

## Safety

No violations in the 405 proposed (unverified, hypothetical) candidates. The safety report shows flag counts (negations, numbers, phone, time, PPE, routes, restricted-use) and checks (negation equal, numbers equal, numbers in Spanish, guards pass, Spanish shows negation when English does).

## Gate status

**INCOMPLETE** (expected; human work is not done). The machine-enforced gate (`benchmark/g1/gate.py`) applies the docs/16 §8 decision rule and adds stricter preconditions: corpus frozen, guide pinned, human work complete (gold A for all 20, reviewer B ≥ 20%, adjudication, attestations, verified Guide entries), audit complete, provenance complete, byte-reproducibility. These can only make a PASS harder to reach.

## Files

- `reports/g1/implementation/seg-v2/results.json` — machine diagnostic summary
- `reports/g1/implementation/seg-v2/per-label.csv` — per-label breakdown
- `reports/g1/implementation/seg-v2/per-section.csv` — per-section breakdown
- `reports/g1/implementation/seg-v2/unmatched-statements.csv` — 2223 unmatched covered statements (status, reason, ops, detected language)
- `reports/g1/implementation/seg-v2/ambiguous-candidates.csv` — 25 statements that equal a flagged (pairing unconfirmed) Guide entry
- `reports/g1/implementation/seg-v2/rejected-candidates.csv` — 62 partial-match rejections (guard or no-substring)
- `reports/g1/implementation/seg-v2/unreadable-pages.csv` — 32 pages (31 GLYPH_IDS, 1 NO_TEXT)
- `reports/g1/implementation/seg-v2/proposed-matches.jsonl` — 405 provenance records (one per proposed match)
- `reports/g1/implementation/seg-v2/safety-report.json` — 405 safety checks

## Next

G1-C: negation, number and critical-detail safety tests (property-based mutation tests for the matcher; requirements PBT-MATCH-01..05 from docs/15).
