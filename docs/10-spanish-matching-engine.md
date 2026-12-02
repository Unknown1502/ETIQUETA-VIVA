# 10 — Spanish Matching Engine (central safety component)

Related: [09 segmentation](09-pdf-parsing-and-segmentation.md) · [11 models](11-domain-data-models.md) · [14 risks](14-safety-security-and-privacy.md) · [15 PBT](15-testing-and-verification.md) · [16 G1](16-coverage-gate-protocol.md) · steering [safety-and-content-rules](../.kiro/steering/safety-and-content-rules.md)

## 1. Contract in one sentence
Given a segmented English statement from one label file, the engine returns either:
- **(a)** a Spanish string that is byte-identical to a human-verified STGPL entry, or to a human-verified template instantiation, whose English side equals the statement under the matching key, with all guards passed and an audit record; or
- **(b)** an unmatched status with a reason.

There is no third option.

The engine is pure (no I/O, no clock, no randomness). Module: `ev_pipeline.match`.

## 2. Guide ingestion (DATA-005, DATA-006)

### 2.1 Input
STGPL 2nd edition PDF, SHA-256 pinned in `data/guide/STGPL-2e-2024-12/source.json`. Edition currency checked per V11.

### 2.2 Extraction
- Sections 6.1–6.10 (T3/T4).
- Tables via `pdfplumber` with column x-ranges anchored on the header words `When to Use`, `English`, `Spanish` (or `English`/`Spanish` for 2-column tables).
- Rows continue across pages.
- Quoted strings (`“…”` or `"…"`) inside a cell are the phrase units.
- Pairing rule: the k-th English quote in a row ↔ the k-th Spanish quote in the same row.
- If the counts differ, the row is marked `NEEDS_MANUAL` and excluded until a human resolves it.
- List tables without rows (e.g. 6.4 Signal Words: `"CAUTION"`, `"WARNING"`, `"DANGER"`, `"DANGER - POISON"` ↔ `"PRECAUCIÓN"`, `"AVISO"`, `"PELIGRO"`, `"PELIGRO - VENENO"`, as extracted on 2026-11-25) pair by order and **must** be verified manually.

### 2.3 Entry identity
- `entryId = "STGPL2-" + section + "-" + zero-padded sequence in section order`, e.g. `STGPL2-6.5.1-003`.
- `enSha256`/`esSha256` are computed over the verbatim strings (quotes removed, internal whitespace collapsed to single spaces, no other change).

### 2.4 Templates
- An English phrase containing a blank (`_{3,}`) or an enumerated alternative in parentheses introduced by "either … or …" becomes a **template candidate**.
- Each slot gets a type:

| Slot type | Accepts | Spanish rendering | Example |
|---|---|---|---|
| `CHOICE` | exactly one of the listed English alternatives (case-insensitive key) | the curated Spanish alternative at the same position, from the same entry | "(either organophosphate or N-methyl-carbamate)" ↔ "(organofosfato o N-metil-carbamato)" |
| `NUMBER_UNIT` | `\d+(\.\d+)?(\s*-\s*\d+(\.\d+)?)?` + unit from the curated unit table | digits copied verbatim; unit from the curated unit table only | (none confirmed in the guide yet; listed for completeness) |
| `NAME_VERBATIM` | 1–6 tokens, letters/digits/hyphen/®, no negation tokens, no terminators | copied verbatim (proper noun) | product name blanks, if present |

- **A template is inactive until `templateVerified = true`.** That requires a human to approve: slot type, alternative mapping, and the instantiation rule including article/gender agreement. Example: the guide Spanish reads "Contiene un _____________ (organofosfato o N-metil-carbamato) que inhibe la colinesterasa". The instantiation rule, i.e. how the blank and parenthetical collapse, must be written down and approved. It is **not** decided in this document (DEC-008).

### 2.5 Verification record (DATA-006)
For every entry: `verifiedBy` (role, not personal data), `verifiedAt`, a check that the extracted EN and ES equal the PDF visually (page reference), a numerals check (numbers in EN appear in ES), a negation check (an EN negation has an ES negation: `no`, `nunca`, `ni`, `sin`, `a menos que`), and status `VERIFIED | REJECTED | NEEDS_MANUAL`. Only `VERIFIED` entries load into the matcher index.

### 2.6 Duplicates
- Same normalized EN with byte-identical ES in several sections → one index key, many `entryRefs`.
- Same EN with different ES → key marked `AMBIGUOUS_IN_GUIDE`; the matcher always rejects it (SAFE-011). Logged for DEC-008.

## 3. Normalization (English matching key only; display text is never normalized beyond whitespace)
```text
key(s):
  1  s = NFKC(s)
  2  map: “ ” „ ‟ ″ → "   ‘ ’ ‚ ′ → '   – — ‑ − → -   NBSP, thin space → space
  3  remove zero-width chars (U+200B–U+200D, U+FEFF) and ® ™ ©
  4  s = casefold(s)
  5  s = collapse_whitespace(s).strip()
  6  remove spaces before , . ; : ) and after (
  7  if s ends with a single "." then drop it
  return s
```
Explicitly **not** done:
- removing words, stopwords or stemming;
- expanding contractions (`don't` ≠ `do not`, so such a sentence is unmatched, which is the safe outcome);
- reordering;
- dropping digits or symbols other than ®™©.

Normalization invariants (property tests, [15](15-testing-and-verification.md)):
- **N1** idempotent: `key(key(s)) == key(s)`.
- **N2** digit sequence preserved: `digits(key(s)) == digits(NFKC(s))`.
- **N3** negation multiset preserved: `neg(key(s)) == neg(casefold(NFKC(s)))`, with `neg` counting `not, no, never, none, nor, without, unless, cannot, n't`.
- **N4** non-empty alphanumeric input → non-empty key.
- **N5** deterministic across platforms (no locale-dependent calls).

## 4. Index
`index: dict[key, list[EntryRef]]`, built only from `VERIFIED` entries. Templates are compiled separately as anchored regexes, `^…$` over the key with named groups per slot. Each template regex is tested to not match its own alternatives with extra words.

## 5. Matching algorithm

### 5.1 Order of attempts (per section instance, left to right)
1. **Span exact**: for every guide entry whose English has k ≥ 2 sentences (split by [09 §8](09-pdf-parsing-and-segmentation.md) rules), try to match k consecutive statements in the same block. The joined keys (single space) must equal the entry key. Longest span first; spans may not overlap; if two different spans of equal length compete → reject both (`UNMATCHED_AMBIGUOUS`).
2. **Single exact**: `index.get(key(statement))`.
3. **Template**: try each verified template regex. Exactly one template with exactly one slot assignment must match; otherwise reject.
4. **Diagnostics only (never displayed as a match):** if some entry key is a strict substring of the statement key → `UNMATCHED_PARTIAL`, recording which entry. This feeds G1 analysis.

### 5.2 Guards (all must pass; any failure → `UNMATCHED_GUARD_FAILED` with guard ID)
| Guard | Rule | SAFE |
|---|---|---|
| G-VER | All entryRefs are `VERIFIED`; templates `templateVerified` | 001 |
| G-AMB | Exactly one distinct Spanish string among candidates | 011 |
| G-NEG | `neg(statementKey) == neg(entryEnglishKeyAfterSlotFill)`; slot values contain no negation tokens | 006 |
| G-NUM | numeric-token sequence equal between statement and filled entry English; every numeral in the English appears in the Spanish output | 007 |
| G-UNIT | unit-token multiset equal (minutes, hours, days, ppm, %, oz, gal, lb, ft, in, m) | 007 |
| G-ROUTE | if `statement.route` exists and the entry English starts with a route prefix (`If swallowed`, `If on skin`, `If inhaled`, `If in eyes`), the routes are equal | 009 |
| G-PPE | for list items in `PPE`, `listHeaderId` is present and preserved in output order | 008 |
| G-SLOT | slot values pass type validation ([§2.4](#24-templates)); ≤ 6 tokens; no terminators | 010 |
| G-SCOPE | statement section ≠ `AG_USE` / `DIRECTIONS` (those become `OUT_OF_GUIDE_SCOPE`) | 013 |

### 5.3 Statuses
`MATCHED_EXACT`, `MATCHED_EXACT_SPAN`, `MATCHED_TEMPLATE`, `UNMATCHED_NO_ENTRY`, `UNMATCHED_PARTIAL`, `UNMATCHED_AMBIGUOUS`, `UNMATCHED_GUARD_FAILED`, `UNMATCHED_UNVERIFIED_ENTRY`, `OUT_OF_GUIDE_SCOPE`, `UNPARSED`. Only the three `MATCHED_*` statuses may carry Spanish.

### 5.4 Route and list structure
- Matching is per statement. **Association is structural**: the package keeps `route` and `listHeaderId`, and the UI renders children under their parent in source order (FR-006, SAFE-008/009).
- A route header line (e.g. `If swallowed:`) is itself a statement. It may match a guide phrase or be unmatched; children keep the parent link either way.

### 5.5 Pseudocode
```python
def match_section(stmts: list[Statement], idx: GuideIndex, tpls: list[Template],
                  engine: EngineInfo) -> list[MatchResult]:
    results: dict[int, MatchResult] = {}
    # 1. spans
    for span in idx.span_candidates(stmts):              # longest-first, deterministic order
        if overlaps(span, results): continue
        if idx.competing_equal_length(span): mark_ambiguous(span, results); continue
        r = accept_if_guards_pass(span.stmts, span.entry_refs, slots={}, kind="MATCHED_EXACT_SPAN")
        assign(results, span, r)
    # 2/3. singles
    for i, s in enumerate(stmts):
        if i in results: continue
        if s.kind == "UNPARSED": results[i] = unmatched(s, "UNPARSED"); continue
        if s.section in OUT_OF_SCOPE: results[i] = unmatched(s, "OUT_OF_GUIDE_SCOPE"); continue
        k = key(s.raw_text)
        refs = idx.exact.get(k)
        if refs:
            results[i] = accept_if_guards_pass([s], refs, {}, "MATCHED_EXACT"); continue
        hits = [(t, m) for t in tpls if t.verified and (m := t.regex.fullmatch(k))]
        if len(hits) == 1:
            t, m = hits[0]
            slots = validate_slots(t, m)                  # raises SlotError -> guard failure
            results[i] = accept_if_guards_pass([s], [t.ref], slots, "MATCHED_TEMPLATE"); continue
        if len(hits) > 1:
            results[i] = unmatched(s, "UNMATCHED_AMBIGUOUS"); continue
        results[i] = unmatched(s, "UNMATCHED_PARTIAL" if idx.is_partial(k) else "UNMATCHED_NO_ENTRY")
    return [results[i] for i in range(len(stmts))]
```
`accept_if_guards_pass` runs every guard in §5.2, computes `esText` (the entry string, or the template instantiation from verified rules only), `esSha256`, and builds the AuditRecord. Any exception → unmatched with the guard ID. **Fail closed.**

## 6. Output examples
Real guide strings below are as extracted from STGPL 2nd ed., p.11 (6.5.1), on 2026-11-25. They must still pass the DATA-006 verification.

GuideEntry:
```json
{
  "schemaVersion": "1.0.0",
  "entryId": "STGPL2-6.5.1-002",
  "edition": "STGPL-2e-2024-12",
  "section": "6.5.1",
  "page": 11,
  "en": "If swallowed: Immediately call a poison control center or doctor or transport the person to the nearest hospital. DO NOT DRINK WATER. Do not administer anything by mouth or make the person vomit unless advised to do so by a doctor.",
  "es": "Si se ingiere: Llame inmediatamente a un centro de control de envenenamientos o a un médico, o transporte a la persona al hospital más cercano. NO BEBA AGUA. No le administre nada por vía oral a la persona o induzca el vómito a menos que así se lo indique un médico.",
  "whenToUse": "If the product contains zinc phosphide … (PRN 2001-1)",
  "isTemplate": false,
  "enSha256": "<computed>", "esSha256": "<computed>",
  "verification": {"status": "NEEDS_MANUAL", "verifiedBy": null, "verifiedAt": null}
}
```
MatchResult and AuditRecord (illustrative structure; the IDs and hashes are placeholders):
```json
{
  "schemaVersion": "1.0.0",
  "statementIds": ["061842-00055-20250729:p2:s14"],
  "status": "MATCHED_EXACT",
  "esText": "<verbatim guide Spanish>",
  "esSha256": "<sha256>",
  "entryRefs": ["STGPL2-6.6.x-00y"],
  "slots": {},
  "guards": {"G-VER":"pass","G-AMB":"pass","G-NEG":"pass","G-NUM":"pass","G-UNIT":"pass","G-ROUTE":"n/a","G-PPE":"n/a","G-SLOT":"n/a","G-SCOPE":"pass"},
  "audit": {
    "labelFileId": "061842-00055-20250729", "labelSha256": "<sha256>", "page": 2,
    "bbox": [72.0, 410.5, 540.2, 430.1],
    "sourceText": "<verbatim English from label>",
    "guide": {"edition": "STGPL-2e-2024-12", "section": "6.6.x", "page": 0, "entryId": "STGPL2-6.6.x-00y"},
    "engine": {"name": "ev_pipeline.match", "version": "1.0.0", "corpusVersion": "1.0.0"}
  }
}
```

## 7. Safety invariants (enforced twice: by the package validator at build time and the render check on device)
1. Every `esText` ∈ {verified entry ES strings} ∪ {verified template instantiations} (SAFE-001).
2. No `esText` exists on a non-`MATCHED_*` result.
3. Negation preserved (G-NEG).
4. Numbers and units preserved (G-NUM, G-UNIT).
5. PPE items keep header and order (G-PPE plus a package order check).
6. Routes not confused (G-ROUTE plus structural parent link).
7. Template slots strictly typed (G-SLOT).
8. Ambiguity rejected (G-AMB).
9. Every `MATCHED_*` has a complete `audit` object (SAFE-012).
10. Determinism: same inputs → identical results (NFR-009).

## 8. Explicitly forbidden implementations
- Fuzzy or similarity thresholds (Levenshtein, embeddings, LLM judges) deciding a match.
- Substring acceptance.
- Generating, editing, completing or "fixing" Spanish.
- Any runtime network or LLM call in `ev_pipeline.match`.
