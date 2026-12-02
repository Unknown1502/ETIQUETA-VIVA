"""Label extraction for the product (docs/09, DATA-009..011, SAFE-003). Builds on the G1 segmenter without changing it.

Every piece of label text ends in exactly one class, with reasons:
  EXTRACTED             clean statement in a guide-covered section; the only class eligible for automatic matching
  SUSPECTED_INCOMPLETE  looks truncated, starts mid-sentence, has unbalanced brackets, or contains an unresolved glyph id
  AMBIGUOUS_LAYOUT      crosses columns or pages, or was split by a heuristic paragraph break
  OCR_REQUIRED          the page has no readable text layer (image-only, or its "text" is raw glyph ids)
  NON_SAFETY            EPA acceptance letters and running headers/footers
  UNRESOLVED            outside the Guide's scope (agricultural-use / directions sections) or not parseable
Unreadable pages are never skipped silently: they appear as OCR_REQUIRED page items and make `complete` False.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from ev_pipeline.extract.lang import detect_language
from ev_pipeline.extract.ocr import NullOcr, OcrEngine, OcrUnavailable
from ev_pipeline.pdf.extract import PageData, extract_pages_from_bytes
from ev_pipeline.pdf.textlayer import PageText, TextLayerReport, text_layer_report
from ev_pipeline.segment.sections import OUT_OF_SCOPE
from ev_pipeline.segment.statements import Parsed, Statement, parse_label
from ev_pipeline.util import sha256_bytes

ExtractClass = Literal["EXTRACTED", "SUSPECTED_INCOMPLETE", "AMBIGUOUS_LAYOUT", "OCR_REQUIRED", "NON_SAFETY", "UNRESOLVED"]
CLASSES: tuple[str, ...] = ("EXTRACTED", "SUSPECTED_INCOMPLETE", "AMBIGUOUS_LAYOUT", "OCR_REQUIRED", "NON_SAFETY", "UNRESOLVED")
DANGLING_END = frozenset({"and", "or", "the", "of", "to", "with", "a", "an", "in", "for", "on", "by", "if", "than", "as", "from", "at", "that", "which"})
GLYPH_ID = re.compile(r"\(cid:\d+\)")
# Pre-sentence markers that make a one-word statement legitimate (signal words on their own line).
ONE_WORD_OK = frozenset({"SIGNAL"})


@dataclass
class ExtractedItem:
    item_id: str
    kind: Literal["STATEMENT", "PAGE", "FURNITURE"]
    page: int
    section_id: str | None
    role: str | None
    text: str
    cls: ExtractClass
    reasons: list[str] = field(default_factory=list)
    lines: list[tuple[int, int, tuple[float, float, float, float]]] = field(default_factory=list)
    route: str | None = None
    block_id: int | None = None
    section_instance: int | None = None
    ocr: dict[str, Any] | None = None  # unverified OCR text, if an engine produced any
    lang: str = "unknown"  # "en" | "es" | "unknown": Spanish PRINTED ON THE LABEL is never English source text

    @property
    def matchable(self) -> bool:
        """Only clean English text (a statement or a section header) may be matched automatically. OCR text, Spanish printed on the
        label, and anything doubtful go to a human."""
        return self.kind == "STATEMENT" and self.role in ("STATEMENT", "HEADER") and self.cls == "EXTRACTED" and self.lang != "es"


@dataclass
class LabelExtraction:
    label_file_id: str
    sha256: str
    n_pages: int
    page_text: list[PageText]
    items: list[ExtractedItem]
    parsed: Parsed
    signal_word: str | None

    @property
    def unreadable_pages(self) -> list[int]:
        return sorted(p.page for p in self.page_text if p.kind != "TEXT")

    @property
    def complete(self) -> bool:
        """False when any page could not be read: the extraction is then known to miss text."""
        return not self.unreadable_pages

    def counts(self) -> dict[str, int]:
        out = dict.fromkeys(CLASSES, 0)
        for it in self.items:
            out[it.cls] += 1
        return out


def _balanced(t: str) -> bool:
    return t.count("(") == t.count(")") and t.count("[") == t.count("]") and t.count('"') % 2 == 0 and t.count("\u201c") == t.count("\u201d")


def classify_statement(s: Statement) -> tuple[ExtractClass, list[str]]:
    """Pure classification of one segmented statement. Order matters: the first applicable rule wins."""
    text = s.raw_text.strip()
    if s.role == "UNPARSED":
        return "UNRESOLVED", ["could not be parsed into a statement"]
    if s.section_id in OUT_OF_SCOPE:
        return "UNRESOLVED", [f"section {s.section_id} is outside the EPA Guide scope; no verified Spanish source exists for it"]
    if GLYPH_ID.search(text) or "\ufffd" in text:
        return "SUSPECTED_INCOMPLETE", ["unresolved glyph id inside the text; a symbol such as a comparison sign may be missing"]
    cols = {c for _, c, _ in s.lines}
    pages = {p for p, _, _ in s.lines}
    reasons: list[str] = []
    if len(cols) > 1:
        reasons.append("lines come from more than one column")
    if len(pages) > 1:
        reasons.append(f"text continues across pages {sorted(pages)}")
    if "heuristic-break" in s.ops or s.confidence == "LOW":
        reasons.append("paragraph boundary was inferred from layout, not punctuation")
    if reasons:
        return "AMBIGUOUS_LAYOUT", reasons
    if s.role == "STATEMENT":
        words = text.split()
        if text[:1].islower():
            reasons.append("starts with a lowercase letter (likely continues a lost line)")
        if text.rstrip().endswith((",", ";", ":", "-", "\u2013")):
            reasons.append("ends with a connecting punctuation mark")
        if words and words[-1].lower().strip(".") in DANGLING_END:
            reasons.append(f"ends with the connecting word '{words[-1]}'")
        if not _balanced(text):
            reasons.append("unbalanced brackets or quotation marks")
        if len(words) < 2 and s.section_id not in ONE_WORD_OK:
            reasons.append("a single word is not a complete statement")
        if reasons:
            return "SUSPECTED_INCOMPLETE", reasons
    return "EXTRACTED", []


def _blank(page: PageData) -> None:
    page.lines, page.n_chars = [], 0


def extract_label(
    data: bytes, label_file_id: str, ocr: OcrEngine | None = None,
    probe: Callable[[bytes], TextLayerReport] = text_layer_report,
    pager: Callable[[bytes], list[PageData]] = extract_pages_from_bytes,
) -> LabelExtraction:
    report = probe(data)
    pages = pager(data)
    ocr = ocr or NullOcr()
    unreadable = {p.page for p in report.pages if p.kind != "TEXT"}
    kinds = {p.page: p for p in report.pages}
    for pg in pages:
        if pg.page in unreadable:
            _blank(pg)  # raw glyph ids must not be segmented as if they were words
    parsed = parse_label(label_file_id, pages, merge_lone_markers=True)
    items: list[ExtractedItem] = []
    for s in parsed.statements:
        cls, reasons = classify_statement(s)
        items.append(ExtractedItem(s.statement_id, "STATEMENT", s.page, s.section_id, s.role, s.raw_text, cls, reasons,
                                   list(s.lines), s.route, s.block_id, s.section_instance, lang=detect_language(s.raw_text)))
    for pg in pages:
        pt = kinds.get(pg.page)
        if pg.page in unreadable and pt is not None:
            why = "image-only page: no text layer" if pt.kind == "NO_TEXT" else "page text is raw glyph ids, not readable characters"
            it = ExtractedItem(f"{label_file_id}:p{pg.page}:page", "PAGE", pg.page, None, None, "", "OCR_REQUIRED", [why])
            try:
                o = ocr.ocr_page(data, pg.page)
                it.ocr = {"text": o.text, "meanConfidence": o.mean_confidence, "engine": o.engine, "verified": False}
                it.reasons.append("OCR text is unverified and is not eligible for matching; a person must confirm the transcription")
            except OcrUnavailable as exc:
                it.reasons.append(str(exc))
            items.append(it)
        elif parsed.page_classes.get(pg.page) == "LETTER":
            items.append(ExtractedItem(f"{label_file_id}:p{pg.page}:page", "PAGE", pg.page, None, None, "", "NON_SAFETY",
                                       ["EPA acceptance correspondence, not label text"]))
    for i, f in enumerate(parsed.furniture, start=1):
        items.append(ExtractedItem(f"{label_file_id}:p{f['page']}:f{i}", "FURNITURE", f["page"], None, None, f["text"], "NON_SAFETY",
                                   ["running header, footer or page number"]))
    items.sort(key=lambda it: (it.page, it.kind != "PAGE", it.item_id))
    return LabelExtraction(label_file_id, sha256_bytes(data), len(pages), report.pages, items, parsed, parsed.signal_word)


def report_dict(ex: LabelExtraction) -> dict[str, Any]:
    """JSON-serialisable per-label extraction report (no safety text is rewritten; counts and reasons only)."""
    reason_counts: dict[str, int] = {}
    for it in ex.items:
        for r in it.reasons:
            reason_counts[r.split(";")[0][:90]] = reason_counts.get(r.split(";")[0][:90], 0) + 1
    return {
        "labelFileId": ex.label_file_id, "sha256": ex.sha256, "pages": ex.n_pages,
        "complete": ex.complete, "unreadablePages": ex.unreadable_pages,
        "pageKinds": {k: sum(1 for p in ex.page_text if p.kind == k) for k in ("TEXT", "NO_TEXT", "GLYPH_IDS")},
        "signalWord": ex.signal_word, "counts": ex.counts(),
        "matchableStatements": sum(1 for it in ex.items if it.matchable),
        "reasonCounts": dict(sorted(reason_counts.items(), key=lambda kv: (-kv[1], kv[0]))),
    }
