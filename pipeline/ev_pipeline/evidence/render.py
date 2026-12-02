"""Page images and statement crops for evidence.

Each page is rendered once; crops are cut from that same raster, so a crop and the highlighted region on the full page show the same
pixels. PNG output has no timestamps, so equal inputs and library versions give equal bytes.
"""

from __future__ import annotations

import hashlib
import io
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image

from ev_pipeline.evidence.bbox import BBox

INK_THRESHOLD = 200  # a crop must contain at least one pixel darker than this (0-255 grey): it is not blank


@dataclass(frozen=True)
class Png:
    data: bytes
    width: int
    height: int

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.data).hexdigest()


def to_png(image: Image.Image) -> Png:
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=False)
    return Png(buf.getvalue(), image.width, image.height)


def render_pages(pdf_path: Path, pages: Iterable[int], scale: float) -> dict[int, Image.Image]:
    """1-based page number -> RGB raster at `scale` pixels per PDF point."""
    out: dict[int, Image.Image] = {}
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        for number in sorted(set(pages)):
            page = doc[number - 1]
            bitmap = page.render(scale=scale)
            out[number] = bitmap.to_pil().convert("RGB")
            bitmap.close()
            page.close()
    finally:
        doc.close()
    return out


def crop(image: Image.Image, box: BBox, page_width: float, page_height: float) -> Image.Image:
    sx, sy = image.width / page_width, image.height / page_height
    left, top = math.ceil(box[0] * sx), math.ceil(box[1] * sy)  # round inward so no pixel outside the crop box is included
    right, bottom = math.floor(box[2] * sx), math.floor(box[3] * sy)
    return image.crop((max(0, left), max(0, top), min(image.width, right), min(image.height, bottom)))


def has_ink(image: Image.Image) -> bool:
    darkest, _ = image.convert("L").getextrema()
    return image.width > 0 and image.height > 0 and int(darkest) < INK_THRESHOLD
