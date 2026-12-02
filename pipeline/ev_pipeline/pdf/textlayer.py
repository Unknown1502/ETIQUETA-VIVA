"""Per-page text-layer detection (docs/09 §2, DATA-009). A scanned page has no characters; extraction must say so, not return "".

A page is one of:
  TEXT          enough real characters
  NO_TEXT       (almost) no characters: an image-only page, OCR is required
  GLYPH_IDS     characters exist but most words are raw `(cid:N)` glyph ids, so the text is not readable (OCR or manual check needed)
"""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Literal

import pdfplumber

PageKind = Literal["TEXT", "NO_TEXT", "GLYPH_IDS"]
MIN_CHARS = 25
CID_TOKEN = re.compile(r"\(cid:\d+\)")
CID_RATIO_LIMIT = 0.5  # share of extracted characters that are raw glyph ids


def cid_ratio(words: list[str]) -> float:
    """Share of extracted characters that are raw `(cid:N)` glyph ids. Several ids glue into one word with no space between
    them (e.g. `(cid:145)(cid:90)(cid:2)`), so this counts characters inside tokens, not whole words."""
    total = sum(len(w) for w in words)
    if total == 0:
        return 0.0
    return sum(len(m.group(0)) for w in words for m in CID_TOKEN.finditer(w)) / total


class NotAPdf(ValueError):
    pass


@dataclass(frozen=True)
class PageText:
    page: int
    kind: PageKind
    n_chars: int
    n_images: int
    cid_ratio: float


@dataclass
class TextLayerReport:
    pages: list[PageText] = field(default_factory=list)

    @property
    def n_pages(self) -> int:
        return len(self.pages)

    def pages_of(self, kind: PageKind) -> list[int]:
        return [p.page for p in self.pages if p.kind == kind]

    @property
    def ocr_required_pages(self) -> list[int]:
        return sorted(p.page for p in self.pages if p.kind != "TEXT")

    @property
    def has_text_layer(self) -> bool:
        """True when at least one page is readable text. Check `ocr_required_pages` for partial coverage."""
        return any(p.kind == "TEXT" for p in self.pages)

    @property
    def fully_text(self) -> bool:
        return bool(self.pages) and all(p.kind == "TEXT" for p in self.pages)


def classify_page(n_chars: int, cid_ratio: float) -> PageKind:
    if n_chars < MIN_CHARS:
        return "NO_TEXT"
    if cid_ratio >= CID_RATIO_LIMIT:
        return "GLYPH_IDS"
    return "TEXT"


def text_layer_report(data: bytes) -> TextLayerReport:
    if not data.startswith(b"%PDF"):
        raise NotAPdf("bytes do not start with %PDF")
    rep = TextLayerReport()
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            n_chars = len(page.chars)
            words = page.extract_words(x_tolerance=3.0) if n_chars else []
            ratio = cid_ratio([w["text"] for w in words])
            rep.pages.append(PageText(i, classify_page(n_chars, ratio), n_chars, len(page.images), round(ratio, 3)))
    return rep
