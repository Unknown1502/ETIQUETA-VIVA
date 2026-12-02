"""Pathway 1: EPA Guide exact matching, wrapped as a translation source (SAFE-001; engine unchanged from G1).

* A MATCHED_* result needs a guide entry a person has VERIFIED (the strict index contains only those). Result: VERIFIED_GUIDE_EXACT.
* A match that touches any text that is not a clean EXTRACTED statement is demoted: layout doubt never produces Spanish.
* An exact match against an UNVERIFIED guide entry is kept as a reviewer-only `candidate` on a PENDING_REVIEW record. It is never
  published, which is how the reviewer console learns what is worth verifying.
"""

from __future__ import annotations

from typing import Any

from ev_pipeline.extract.label import ExtractedItem, LabelExtraction
from ev_pipeline.match.engine import Result, Stmt, match_all
from ev_pipeline.match.index import build_index
from ev_pipeline.segment.statements import Statement, split_sentences
from ev_pipeline.translate.records import Provenance, TranslationRecord

GUIDE_EDITION = "STGPL-2e-2024-12"


def _view(s: Statement) -> Stmt:
    return Stmt(s.statement_id, s.page, s.bbox, s.section_id, s.section_instance, s.block_id, s.role, s.raw_text, s.route, s.list_header_id)


def provenance_of(ex: LabelExtraction, items: list[ExtractedItem]) -> Provenance:
    lines = [ln for it in items for ln in it.lines]
    boxes = [bb for _, _, bb in lines] or [(0.0, 0.0, 0.0, 0.0)]
    bbox = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    return Provenance(ex.label_file_id, ex.sha256, items[0].item_id, items[0].page, bbox, tuple(lines))


def _record(ex: LabelExtraction, items: list[ExtractedItem], status: str, reasons: list[str], **kw: Any) -> TranslationRecord:
    first = items[0]
    return TranslationRecord(first.item_id, first.section_id or "", first.route, " ".join(i.text for i in items), status,
                             provenance_of(ex, items), reasons=reasons, covers=[i.item_id for i in items], **kw)


def records_from_guide(ex: LabelExtraction, entries: list[dict[str, Any]], corpus_version: str = "product") -> list[TranslationRecord]:
    """One record per matched group or statement. Order follows the label."""
    by_id = {it.item_id: it for it in ex.items if it.kind == "STATEMENT"}
    stmts = [s for s in ex.parsed.statements if s.statement_id in by_id and s.role != "UNPARSED"]
    views = [_view(s) for s in stmts]
    strict = match_all(views, build_index(entries, hypothetical=False, sentence_split=split_sentences), ex.label_file_id, ex.sha256, corpus_version, split_sentences)
    hypo = match_all(views, build_index(entries, hypothetical=True, sentence_split=split_sentences), ex.label_file_id, ex.sha256, corpus_version, split_sentences)
    hypo_by_first = {h.statement_ids[0]: h for h in hypo}
    out: list[TranslationRecord] = []
    for r in strict:
        group = [by_id[i] for i in r.statement_ids]
        if all(i.lang == "es" for i in group):
            continue  # Spanish printed on the label is not an English statement; the official-label pathway handles it
        out.append(_from_result(ex, group, r, hypo_by_first.get(r.statement_ids[0])))
    for it in ex.items:  # statements the matcher never saw (UNPARSED) still need a record: nothing may vanish
        if it.kind == "STATEMENT" and it.role == "UNPARSED":
            out.append(_record(ex, [it], "UNAVAILABLE", ["statement could not be parsed"]))
    return out


def _from_result(ex: LabelExtraction, group: list[ExtractedItem], r: Result, hyp: Result | None) -> TranslationRecord:
    if r.status in ("MATCHED_EXACT", "MATCHED_EXACT_SPAN", "MATCHED_TEMPLATE"):
        bad = [i for i in group if not i.matchable]
        if bad:
            return _record(ex, group, "UNAVAILABLE", [f"a guide entry matched, but the text is {bad[0].cls}: " + "; ".join(bad[0].reasons)])
        if r.status == "MATCHED_TEMPLATE" or not r.es_text:
            return _record(ex, group, "AMBIGUOUS", ["unexpected template match; templates are not enabled"])
        src = {"kind": "GUIDE_EXACT", "guide": GUIDE_EDITION, "entryRefs": list(r.entry_refs), "esSha256": r.es_sha256,
               "guards": r.guards, "statementIds": [i.item_id for i in group]}
        return _record(ex, group, "VERIFIED_GUIDE_EXACT", [], es_text=r.es_text, source=src)
    if r.status == "UNMATCHED_AMBIGUOUS":
        return _record(ex, group, "AMBIGUOUS", [r.reason or "several guide entries compete for this statement"])
    if r.status == "UNMATCHED_GUARD_FAILED":
        return _record(ex, group, "AMBIGUOUS", [r.reason or "a safety guard rejected the match"])
    why = r.reason or r.status
    not_clean = [i for i in group if not i.matchable]
    if not_clean and r.status not in ("OUT_OF_GUIDE_SCOPE",):
        why = f"{why}; text is {not_clean[0].cls}"
    if hyp is not None and hyp.status in ("HYPOTHETICAL_EXACT", "HYPOTHETICAL_EXACT_SPAN") and not not_clean:
        cand = {"origin": "GUIDE_UNVERIFIED", "entryRefs": list(hyp.entry_refs), "guards": hyp.guards,
                "note": "exact English match to a guide entry nobody has verified; reviewer-only, never published"}
        return _record(ex, group, "PENDING_REVIEW", ["matches an unverified guide entry"], candidate=cand)
    return _record(ex, group, "UNAVAILABLE", [why])
