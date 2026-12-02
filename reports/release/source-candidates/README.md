# Real bilingual label candidates: human-review packets

**Produced:** 2026-11-27 by Claude Code (not Kiro), as isolated input for the Kiro integration lead. No file outside this folder was changed.
**Status of every association in this folder:** `HUMAN_REVIEW_REQUIRED`. Nothing here is approved worker content.
**No Spanish was typed, generated, translated or edited by hand.** Every Spanish string in the CSV files is copied by script from the PDF text layer. The page images are the authority; the CSV text is a convenience copy.

## Summary

| Candidate | Use | Spanish location | EPA action on this label file | Verdict for the worker demo |
|---|---|---|---|---|
| **087290-00035-20220824**: WILLOWOOD PARAQUAT CONCENTRATE, EPA Reg. 87290-35 | Restricted-use agricultural herbicide; 257 PPLS use sites (beans, peas, berries, brassica greens, rhubarb, forestry, and more) | Bordered two-column English/Spanish tables on pages 42–49 (package sticker, counter card, PPE, first aid, emergency numbers) | Accepted as labeling, Decision No. 578845 ("Registration Review Label Mitigation for Paraquat Dichloride"); "a stamped copy of your labeling is enclosed" | **Recommended primary candidate.** Crop-relevant, and the Spanish sits next to the English row by row |
| **007173-00258-20260415**: product name on the EPA letter is DIFETHIALONE SOFT BAIT, EPA Reg. 7173-258 (the mandate's "FIRST STRIKE 40 SOFT BAIT"; brand name not yet confirmed against PPLS) | Rodenticide bait, indoor and outdoor, in and around buildings. The label says "Do not apply directly to food or feed crops." | Spanish on page 3 (directions, first aid, hazards) and page 5 (application, storage and disposal); English on pages 4 and 6 | PRN 98-10 **notification** (addition of an optional referral statement), stamped "Notification" | Real and verified as a document, but **not crop use**. Use only as a second example of the pipeline, not as worker-coverage evidence |

**Not a candidate: Lannate LV, EPA Reg. 61842-55, label 061842-00055-20250729.**
- The real file is 1,457,894 bytes, SHA-256 `e059bec7e83132eade0ed768e1ef76083ec5ee07b470b01e5aa3bc8fd8880add`.
- It is English apart from the standard required Spanish advisory line and the signal word.
- Pages 4–33 have no Unicode text layer (`(cid:N)` glyphs only), so statement extraction needs OCR.
- The app's demo file of the same name is a 68-byte placeholder.

## Provenance and hashes

| File | Bytes | SHA-256 | Retrieval |
|---|---|---|---|
| `007173-00258-20260415/007173-00258-20260415.pdf` | 197,321 | `fe7ba1779f94bdbd2c50ee248af2c8e579269ef502d070e5fd853976328bcd29` | `https://www3.epa.gov/pesticides/chem_search/ppls/007173-00258-20260415.pdf`, HTTP 200 `application/pdf`, 2026-11-27; `%PDF-1.7` header and `%%EOF` trailer |
| Paraquat label (not copied here; already in the frozen G1 corpus at `benchmark/g1/corpus/pdfs/087290-00035-20220824.pdf`) | 995,406 | `63e1707609a5cc43044936082f82f7053c29995a8277634478a5913d94239ea6` | Re-downloaded live from `https://www3.epa.gov/pesticides/chem_search/ppls/087290-00035-20220824.pdf` on 2026-11-27. **The hash matches the frozen corpus copy** (two independent retrievals) |

## What the sources do and do not establish

- **Paraquat.** The Spanish text is part of labeling EPA accepted on 2022-08-24. The pages also carry the registrant's header "(EPA Approved Nov. 14, 2018)". The EPA letter says nothing separately about the accuracy of the Spanish wording. Say "Spanish text in EPA-accepted labeling"; do not say "EPA-approved translation".
- **FIRST STRIKE.** A notification is not an EPA review of the Spanish text. Say "Spanish text present in an EPA-hosted PPLS document".
- **Current version.** Paraquat 2022-08-24 is the newest PDF in the PPLS record captured on 2026-11-26. On 2026-11-27 the PPLS API (`ordspub.epa.gov`) refused connections from this machine and from an independent fetcher (empty response), so currency could not be re-checked today.

## Files

| Path | Contents |
|---|---|
| `087290-00035-20220824/row-candidates.csv` | **35 proposed English↔Spanish pairs**, one per bilingual table row, pages 42–49. Columns for reviewer name, qualification, decision, disagreement, and a second reviewer |
| `087290-00035-20220824/paragraphs.csv` | Paragraph-level verbatim extraction of pages 3, 4 and 41–49, with language guess and unmapped-glyph flag |
| `087290-00035-20220824/metadata.json` | Product identity, use-site examples, provenance statement, open questions |
| `087290-00035-20220824/pages/page-NN.png` | Page images (2×) for review |
| `007173-00258-20260415/` | The PDF; paragraphs; `section-candidates.csv` (heading pairs by order of appearance, low confidence); metadata; page images |
| `tools/` | The scripts that produced this folder (`build_review_packet.py`, `table_pairs.py`); run with `python -P -E` |

## Known extraction limits

- `(cid:120)` in paraquat cells is the bullet glyph (•) without a Unicode mapping, confirmed on the page-48 image. It is kept as extracted.
- Page 41 (cap sticker) and some sticker rows did not form two text cells, so they have no pair. Review them from the page images.
- Bracketed alternates such as `[Willowood Paraquat 3 SL] {or} [this product]` are master-label options and appear in both languages.
- Language guesses use function-word counts. `UNDETERMINED` mostly means a short line.

## What a human must do

1. A qualified bilingual reviewer opens each row in `row-candidates.csv` next to its page image and records a decision: `APPROVED_ASSOCIATION`, `REJECTED`, or `NEEDS_DISCUSSION`, with notes.
2. A second, independent reviewer checks the approved rows (separation of duties, per the project's ADR-002 and steering I2(A)).
3. Only then may the review service mark a pair as an approved official-label association. Until then the app shows English with the unavailable notice.
4. No agent may fill in the reviewer columns, and no agent may invent a reviewer or a qualification.
