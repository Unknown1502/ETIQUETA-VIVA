"""Page classification (docs/09 §4): LETTER (EPA acceptance correspondence), LABEL, OTHER, NO_TEXT_LAYER."""

from __future__ import annotations

import re

from ev_pipeline.pdf.extract import PageData
from ev_pipeline.segment.sections import detect_header

LETTER_MARKERS = re.compile(r"(^|\n)\s*(Subject:|EPA Registration Number:|Dear\b|Sincerely\b|Application Date:|Decision Number:)", re.I)


def classify_page(page: PageData) -> str:
    if page.n_chars == 0:
        return "NO_TEXT_LAYER"
    head = page.lines[:40]
    text = "\n".join(l.text for l in head)
    has_header = any(detect_header(l.text) for l in head)
    if len(LETTER_MARKERS.findall(text)) >= 2 and not has_header:
        return "LETTER"
    return "LABEL" if has_header else "OTHER"
