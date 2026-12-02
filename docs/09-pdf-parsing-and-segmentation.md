# 09 — PDF Parsing and Segmentation

Related: [10 matcher](10-spanish-matching-engine.md) · [16 G1](16-coverage-gate-protocol.md) · [11 models](11-domain-data-models.md)

This is the highest-risk subsystem. T6 showed that naive splitting lost matches to bullet glyphs (rendered "y") and merged headings.

## 1. Pipeline stages
```mermaid
flowchart LR
  A[PDF bytes] --> B[Page classification: letter / label / other]
  B --> C[Word extraction with bbox]
  C --> D[Column + reading-order reconstruction]
  D --> E[Line assembly + de-hyphenation]
  E --> F[Section detection]
  F --> G[Block structure: paragraph / list / table]
  G --> H[Statement segmentation]
  H --> I[Statements + UNPARSED regions]
```

## 2. Extraction (DATA-009)
- `pdfplumber.open(path)`, per page `page.extract_words(keep_blank_chars=False, use_text_flow=False, extra_attrs=["fontname","size"])`. Each word records `page` (1-based), `x0,x1,top,bottom`, `fontname`, `size`.
- Run in a subprocess with a 120 s timeout per PDF.
- Unicode: keep the raw text. All normalization happens later and records an offset map.

## 3. Reading order and columns
- Columns are detected per page by clustering word `x0` positions. A column gap is ≥ 18 pt of vertical whitespace runs covering ≥ 60% of the page height.
- Order: columns left→right, top→bottom within a column. Full-width blocks (spanning > 70% of the width) break column flow and are ordered by `top`.
- Boxes such as "FIRST AID" tables are detected via `page.rects`/`page.lines`. Words inside a rectangle form a box block.
- Result: a sequence of **lines** `{page, bbox, text, fontsize, bold}` with source word indices.

## 4. Page classification
- Stamped PDFs start with EPA correspondence (T5).
- Pages whose first 40 lines contain `Subject:`, `EPA Registration Number:`, `Dear` or `Sincerely` patterns and no section headers → `LETTER`. These are excluded from statements but recorded.
- Pages with a recognised section header → `LABEL`. Others → `OTHER`, kept and scanned for headers.

## 5. De-hyphenation and line joining
- Join a line ending in `-` with the next line only if the next line starts lowercase **and** the joined token appears in a wordlist built from the guide's English text plus a standard English dictionary. Otherwise keep the hyphen (protects `N-methyl`, `15-20`).
- Bullet glyphs to strip at the start of a line: `•`, `▪`, `◦`, `‣`, `·`, `-` (only when followed by a space), `*`, `●`, and **a single `y` or `n` followed by a space when the line's first font is a Wingdings/Symbol/ZapfDingbats variant** (T6 artefact). Stripping is recorded in the offset map.

## 6. Section detection (DATA-010)
Guide-covered section headers (case-insensitive, whitespace-tolerant). The table is extended during G1 annotation and every addition is reviewed:

| Section ID | Header patterns (regex, anchored to line start) | Guide section |
|---|---|---|
| `SIGNAL` | `^(DANGER|WARNING|CAUTION)(\s*[-–—]\s*POISON)?\b` | 6.4 |
| `KOOROC` | `^KEEP OUT OF REACH OF CHILDREN` | 6.1 |
| `RUP` | `^RESTRICTED USE PESTICIDE` | 6.2 |
| `MISUSE` | `inconsistent with its labeling` (statement-level, not a header) | 6.3 |
| `FIRST_AID` | `^FIRST AID\b` | 6.5 |
| `PRECAUTIONARY` | `^PRECAUTIONARY STATEMENTS\b`, `^HAZARDS TO HUMANS( AND DOMESTIC ANIMALS)?\b` | 6.6 |
| `PPE` | `^PERSONAL PROTECTIVE EQUIPMENT\b`, `^\(?PPE\)?\b` | 6.7 |
| `ENV` | `^ENVIRONMENTAL HAZARDS\b` | 6.8 |
| `PHYSCHEM` | `^PHYSICAL (OR|AND) CHEMICAL HAZARDS\b` | 6.9 |
| `STORAGE` | `^STORAGE AND DISPOSAL\b`, `^PESTICIDE STORAGE\b`, `^PESTICIDE DISPOSAL\b`, `^CONTAINER HANDLING\b` | 6.10 |
| `AG_USE` (out of guide scope) | `^AGRICULTURAL USE REQUIREMENTS\b` | — (T4) |
| `DIRECTIONS` (stop) | `^DIRECTIONS FOR USE\b` | — |

A section runs until the next recognised header. **Booklet labels repeat sections.** Each occurrence is kept as a separate section instance with its own page reference. Duplicates are not merged.

## 7. Block structure
- **List**: ≥ 2 consecutive lines starting with stripped bullets, or a header line ending in `:` followed by short lines (≤ 12 words). The list keeps `headerLineId` (SAFE-008).
- **First-aid table**: a box with a route cell (`If swallowed`, `If on skin or clothing`, `If inhaled`, `If in eyes`) and instruction cells. Each instruction keeps `route` (SAFE-009). The reconstructed sentence form is `"<route>: <instruction>"` **only** for matching against guide entries that are themselves route-prefixed (see [10 §5.4](10-spanish-matching-engine.md)).
- **Paragraph**: everything else.

## 8. Statement segmentation (DATA-011)
1. Split paragraph text on sentence terminators `. ! ?` followed by whitespace and an uppercase letter or a bullet.
2. Do **not** split on abbreviations: `e.g.`, `i.e.`, `No.`, `Reg.`, `approx.`, `min.`, `oz.`, `U.S.`, `etc.`, decimal numbers (`2.5`), or within parentheses.
3. A colon-terminated route or header line is its own statement unit with `role = HEADER`.
4. Each statement records `page`, `bbox` (union of word boxes), `sectionId`, `sectionInstance`, `blockType`, `listHeaderId?`, `route?`, `rawText`, `offsetMap`, and `confidence ∈ {HIGH, MEDIUM, LOW}`:
   - **HIGH**: single column, no hyphen joins, terminator found.
   - **MEDIUM**: a join or bullet strip happened.
   - **LOW**: column inference ambiguous or text crosses a box boundary.
5. **Never drop text.** Any span the segmenter cannot place (rotated text, garbled encoding, overlapping columns) becomes `UNPARSED{page,bbox,rawText}` inside its section and counts in coverage denominators (FR-013, [16](16-coverage-gate-protocol.md)).

## 9. Unicode normalization (applies to matching keys only, never to display text)
NFKC; curly quotes → `"`/`'`; dashes `– — ‑ −` → `-`; NBSP → space; collapse whitespace; strip zero-width characters; `®`/`™` are removed from the key only. Full rules and invariants: [10 §3](10-spanish-matching-engine.md).

## 10. OCR fallback (build-time)
Scanned labels with no text layer (`len(page.chars)==0` on a label page) → the label is marked `NO_TEXT_LAYER` and excluded from the catalog in MVP. OCR of label PDFs is **not** in MVP because it adds an untested error source to safety text.

## 11. Benchmark for the parser (feeds G1)
- **Extraction recall** = gold eligible statements recovered with identical normalized text / gold total ([16 §5](16-coverage-gate-protocol.md)).
- Per-label diagnostics: section boundaries found vs gold; list/route association accuracy; count of `UNPARSED`.
- Artefacts: `benchmark/g1/results/extraction-{labelFileId}.json`.

## 12. Known hard cases (to test explicitly)
| Case | Test fixture (to collect in Phase 0) |
|---|---|
| Bullet glyph rendered as a letter (T6, Warrior II) | `000100-01295-20250703` |
| Product-specific first-aid lines mixed with standard lines (T6, Parazone) | `089432-00001-20250821` |
| Acceptance-letter preamble | any stamped label |
| Booklet repeating sections | TBD during corpus selection |
| First-aid table with route column | TBD |
| Hyphenated chemical names (`N-methyl`) | guide 6.5.1 |
