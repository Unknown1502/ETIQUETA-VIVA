"""Label PDF text extraction with page and bbox per line (docs/09 §2-3, DATA-009).

Raw text is kept. Any later normalization records what it changed. Words carry bbox, font name and size.
"""

from __future__ import annotations

import io
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber

log = logging.getLogger(__name__)

X_TOL_RATIO = 0.15  # scales with font size; default x_tolerance=3 merged words on the Parazone label
LINE_TOL = 2.5
CID_RE = re.compile(r"^\(cid:(\d+)\)$")
SYMBOL_FONT_RE = re.compile(r"wingding|symbol|zapf|dingbat", re.I)
MIN_COLUMN_GAP = 14.0


@dataclass
class Word:
    text: str
    x0: float
    x1: float
    top: float
    bottom: float
    font: str
    size: float

    @property
    def is_bullet_glyph(self) -> bool:
        return bool(CID_RE.match(self.text)) and bool(SYMBOL_FONT_RE.search(self.font))


@dataclass
class Line:
    page: int
    column: int  # 0 = single/left, 1 = right
    words: list[Word]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def x0(self) -> float:
        return min(w.x0 for w in self.words)

    @property
    def x1(self) -> float:
        return max(w.x1 for w in self.words)

    @property
    def top(self) -> float:
        return min(w.top for w in self.words)

    @property
    def bottom(self) -> float:
        return max(w.bottom for w in self.words)

    @property
    def size(self) -> float:
        return max(w.size for w in self.words)

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return (round(self.x0, 1), round(self.top, 1), round(self.x1, 1), round(self.bottom, 1))


@dataclass
class PageData:
    page: int
    width: float
    height: float
    n_chars: int
    columns: int
    lines: list[Line] = field(default_factory=list)
    x_tolerance: float = 3.0


def _group_lines(words: list[Word]) -> list[list[Word]]:
    rows: list[list[Word]] = []
    for w in sorted(words, key=lambda w: (round(w.top, 1), w.x0)):
        if rows and abs(rows[-1][0].top - w.top) <= LINE_TOL:
            rows[-1].append(w)
        else:
            rows.append([w])
    for r in rows:
        r.sort(key=lambda w: w.x0)
    return rows


def detect_column_split(words: list[Word], width: float, min_gap: float = MIN_COLUMN_GAP) -> float | None:
    """Return an x position that splits the page into two columns, or None.

    A split exists when a vertical band >= MIN_COLUMN_GAP wide near the centre is crossed by (almost) no words
    that span it, and both sides hold substantial text.
    """
    if len(words) < 40:
        return None
    lo, hi = int(width * 0.30), int(width * 0.70)
    occupied = [0] * (int(width) + 2)
    for w in words:
        for x in range(max(0, int(w.x0)), min(len(occupied), int(w.x1) + 1)):
            occupied[x] += 1
    best: tuple[int, int] | None = None
    run_start: int | None = None
    for x in range(lo, hi + 1):
        free = occupied[x] <= max(1, len(words) // 200)
        if free and run_start is None:
            run_start = x
        if (not free or x == hi) and run_start is not None:
            end = x - 1 if not free else x
            if end - run_start + 1 >= min_gap and (best is None or end - run_start > best[1] - best[0]):
                best = (run_start, end)
            run_start = None
    if best is None:
        return None
    split = (best[0] + best[1]) / 2
    left = sum(1 for w in words if w.x1 <= split)
    right = sum(1 for w in words if w.x0 >= split)
    crossing = len(words) - left - right
    if left < 0.25 * len(words) or right < 0.25 * len(words) or crossing > 0.03 * len(words):
        return None
    return split


_LONG_ALPHA = re.compile(r"^[A-Za-z]{18,}$")


def _looks_merged(raw: list[dict[str, Any]]) -> bool:
    """True when many tokens are long letter-only runs, i.e. the default tolerance glued words together (Parazone label)."""
    if len(raw) < 30:
        return False
    long_n = sum(1 for w in raw if _LONG_ALPHA.match(w["text"]))
    return long_n >= 3 and long_n / len(raw) >= 0.015


def extract_page_words(page: "pdfplumber.page.Page") -> tuple[list[dict[str, Any]], float]:
    """Default tolerance first (keeps small-caps text intact), tighter only if words merged. Returns (words, x_tolerance)."""
    for tol in (3.0, 1.5):
        raw = page.extract_words(x_tolerance=tol, keep_blank_chars=False, use_text_flow=False, extra_attrs=["fontname", "size"])
        if not _looks_merged(raw):
            return raw, tol
    return raw, 1.5


PRODUCT_MIN_COLUMN_GAP = 8.0  # bilingual labels print English and Spanish columns about 10pt apart; G1 keeps the 14pt default


def extract_pages_from_bytes(data: bytes) -> list[PageData]:
    return extract_pages(io.BytesIO(data), min_gap=PRODUCT_MIN_COLUMN_GAP)


def extract_pages(pdf_path: Path | io.BytesIO, min_gap: float = MIN_COLUMN_GAP) -> list[PageData]:
    pages: list[PageData] = []
    with pdfplumber.open(pdf_path) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            raw, xtol = extract_page_words(page)
            words = [Word(w["text"], w["x0"], w["x1"], w["top"], w["bottom"], w.get("fontname", ""), float(w.get("size", 0))) for w in raw]
            split = detect_column_split(words, float(page.width), min_gap)
            pd = PageData(i, float(page.width), float(page.height), len(page.chars), 2 if split else 1)
            pd.x_tolerance = xtol
            if split:
                for col, sel in ((0, [w for w in words if w.x1 <= split]), (1, [w for w in words if w.x0 >= split])):
                    for r in _group_lines(sel):
                        pd.lines.append(Line(i, col, r))
            else:
                for r in _group_lines(words):
                    pd.lines.append(Line(i, 0, r))
            pages.append(pd)
    return pages
