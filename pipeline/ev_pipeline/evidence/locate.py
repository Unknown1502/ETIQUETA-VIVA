"""Locate the printed region of a statement on a PDF page.

- Bilingual table rows: the pdfplumber table-cell box of the English cell and of the Spanish cell, separately. The row is found
  with the same `find_tables()` / `extract()` indexing that produced the accepted packet, and each cell's text must equal the
  packet's verbatim text, so a box can never belong to a different row.
- Other statements: the union of the word boxes of the single contiguous word sequence that spells the statement.

Anything that cannot be established exactly is `UNAVAILABLE` with a reason. There is no full-page fallback.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from ev_pipeline.evidence.bbox import BBox, problem, rounded, union

TABLE_CELL = "PDFPLUMBER_TABLE_CELL"
WORD_UNION = "PDFPLUMBER_WORD_UNION"
_CID = re.compile(r"\(cid:\d+\)")


@dataclass(frozen=True)
class Region:
    bbox_status: Literal["OK", "UNAVAILABLE"]
    bbox: BBox | None
    method: str
    reason: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {"bboxStatus": self.bbox_status, "bbox": list(self.bbox) if self.bbox is not None else None, "method": self.method,
                "reason": self.reason}


@dataclass(frozen=True)
class WordBox:
    text: str
    x0: float
    top: float
    x1: float
    bottom: float


def unavailable(method: str, reason: str) -> Region:
    return Region("UNAVAILABLE", None, method, reason)


def checked(box: BBox | None, width: float, height: float, method: str) -> Region:
    why = problem(box, width, height)
    if why is not None or box is None:
        return unavailable(method, why or "NO_BOX")
    return Region("OK", rounded(box), method)


def _clean(cell: str) -> str:
    return cell.replace("\n", " ").strip()  # identical to the packet tool (reports/release/source-candidates/tools/table_pairs.py)


def table_row_regions(page: Any, table_no: int, row_no: int, en_text: str, es_text: str) -> tuple[Region, Region]:
    """(English cell region, Spanish cell region) for 1-based table and row numbers on a pdfplumber page."""
    width, height = float(page.width), float(page.height)
    tables = page.find_tables()
    if not 1 <= table_no <= len(tables):
        return unavailable(TABLE_CELL, "TABLE_NOT_FOUND"), unavailable(TABLE_CELL, "TABLE_NOT_FOUND")
    table = tables[table_no - 1]
    texts_by_row, rows = table.extract(), table.rows
    if not 1 <= row_no <= len(texts_by_row) or len(rows) != len(texts_by_row):
        return unavailable(TABLE_CELL, "ROW_NOT_FOUND"), unavailable(TABLE_CELL, "ROW_NOT_FOUND")
    texts, cells = texts_by_row[row_no - 1], rows[row_no - 1].cells
    filled = [i for i, c in enumerate(texts) if c is not None and _CID.sub("", c).strip()]
    if len(filled) != 2:
        return unavailable(TABLE_CELL, "ROW_NOT_TWO_CELLS"), unavailable(TABLE_CELL, "ROW_NOT_TWO_CELLS")
    out: list[Region] = []
    for index, expected in zip(filled, (en_text, es_text), strict=True):
        cell_text, box = texts[index], cells[index] if index < len(cells) else None
        if cell_text is None or _clean(cell_text) != expected:
            out.append(unavailable(TABLE_CELL, "CELL_TEXT_MISMATCH"))
        elif box is None:
            out.append(unavailable(TABLE_CELL, "CELL_BOX_MISSING"))
        else:
            out.append(checked((float(box[0]), float(box[1]), float(box[2]), float(box[3])), width, height, TABLE_CELL))
    return out[0], out[1]


def page_words(page: Any) -> list[WordBox]:
    return [WordBox(str(w["text"]), float(w["x0"]), float(w["top"]), float(w["x1"]), float(w["bottom"])) for w in page.extract_words()]


def word_union_region(words: list[WordBox], text: str, width: float, height: float) -> Region:
    """Union of the word boxes of the one contiguous word sequence equal to `text` (whitespace-separated tokens)."""
    target = text.split()
    if not target:
        return unavailable(WORD_UNION, "EMPTY_TEXT")
    tokens = [w.text for w in words]
    n = len(target)
    starts = [i for i in range(len(tokens) - n + 1) if tokens[i:i + n] == target]
    if not starts:
        return unavailable(WORD_UNION, "TEXT_NOT_FOUND")
    if len(starts) > 1:
        return unavailable(WORD_UNION, "TEXT_NOT_UNIQUE")
    box = union((w.x0, w.top, w.x1, w.bottom) for w in words[starts[0]:starts[0] + n])
    return checked(box, width, height, WORD_UNION)
