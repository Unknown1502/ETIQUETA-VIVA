"""Process one label PDF end to end: extract -> classify -> segment -> match. Returns a JSON-serialisable dict.

I/O (reading the PDF and the guide entries) happens here and in the callers, never inside `ev_pipeline.match`.
"""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ev_pipeline.match.engine import Result, Stmt, match_all
from ev_pipeline.match.index import build_index
from ev_pipeline.pdf.extract import extract_pages
from ev_pipeline.segment.sections import COVERED
from ev_pipeline.segment.statements import SEG_V1, SegmentRules, Statement, parse_label, split_sentences
from ev_pipeline.util import sha256_bytes


def load_entries(guide_dir: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    entries = json.loads((guide_dir / "entries.json").read_text(encoding="utf-8"))["entries"]
    source = json.loads((guide_dir / "source.json").read_text(encoding="utf-8"))
    return entries, source


def _stmt_view(s: Statement) -> Stmt:
    return Stmt(s.statement_id, s.page, s.bbox, s.section_id, s.section_instance, s.block_id, s.role, s.raw_text, s.route, s.list_header_id)


def result_dict(r: Result) -> dict[str, Any]:
    return {
        "statementIds": list(r.statement_ids),
        "status": r.status,
        "esText": r.es_text,
        "esSha256": r.es_sha256,
        "entryRefs": list(r.entry_refs),
        "guards": r.guards,
        "reason": r.reason,
        "audit": r.audit,
    }


def process_label(pdf_path: Path, label_file_id: str, entries: list[dict[str, Any]], corpus_version: str,
                  rules: SegmentRules = SEG_V1) -> dict[str, Any]:
    """`rules` selects the segmentation version; the default SEG_V1 reproduces the recorded G1 baseline. The matcher is unchanged."""
    data = pdf_path.read_bytes()
    label_sha = sha256_bytes(data)
    pages = extract_pages(pdf_path)
    parsed = parse_label(label_file_id, pages, rules=rules)
    stmts = [s for s in parsed.statements]
    views = [_stmt_view(s) for s in stmts]
    out: dict[str, Any] = {
        "labelFileId": label_file_id,
        "labelSha256": label_sha,
        "bytes": len(data),
        "pages": parsed.n_pages,
        "pageClasses": {str(k): v for k, v in sorted(parsed.page_classes.items())},
        "signalWordOnLabel": parsed.signal_word,
        "sectionInstances": parsed.section_instances,
        "statements": [asdict(s) for s in stmts],
        # Not written by benchmark/g1/run.py (it selects its keys), so the v1 baseline artifacts are unchanged by these.
        "segmentationRules": parsed.rules_version,
        "textLayer": {str(k): v for k, v in sorted(parsed.text_layer.items())},
        "printedPages": {str(k): v for k, v in sorted(parsed.printed_pages.items())},
        "furniture": parsed.furniture,
    }
    for mode, hypo in (("strict", False), ("hypothetical", True)):
        idx = build_index(entries, hypothetical=hypo, sentence_split=split_sentences)
        res = match_all(views, idx, label_file_id, label_sha, corpus_version, split_sentences)
        out[mode] = {"indexEntries": idx.n_entries, "results": [result_dict(r) for r in res]}
    covered = [s for s in stmts if s.section_id in COVERED]
    out["summary"] = {
        "statements": len(stmts),
        "coveredSectionStatements": len(covered),
        "strictStatuses": _count(out["strict"]["results"]),
        "hypotheticalStatuses": _count(out["hypothetical"]["results"]),
    }
    return out


def _count(results: list[dict[str, Any]]) -> dict[str, int]:
    c: dict[str, int] = {}
    for r in results:
        c[r["status"]] = c.get(r["status"], 0) + 1
    return dict(sorted(c.items()))
