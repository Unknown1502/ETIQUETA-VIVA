"""SYNTHETIC test PDFs (reportlab). None of this text is a real label. Used to exercise text-layer and extraction states."""

from __future__ import annotations

import io

from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas


def make_pdf(pages: list[list[str] | None]) -> bytes:
    """Each page is a list of text lines (real text layer) or None (an image-only page with no characters at all)."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792), invariant=1)  # invariant: no timestamp/ID, so equal input gives equal bytes
    c.setTitle("SYNTHETIC TEST DOCUMENT")
    for lines in pages:
        if lines is None:
            img = Image.new("RGB", (600, 200), "white")
            ImageDraw.Draw(img).text((10, 10), "SYNTHETIC SCANNED PAGE", fill="black")
            c.drawImage(ImageReader(img), 72, 500, width=400, height=133)
        else:
            y = 720
            for ln in lines:
                c.setFont("Helvetica", 11)
                c.drawString(72, y, ln)
                y -= 16
        c.showPage()
    c.save()
    return buf.getvalue()


def make_two_column_pdf(header: str, left: list[str], right: list[str]) -> bytes:
    """One page: a header line, then an English column at x=46 and a second-language column at x=300, like a bilingual EPA label."""
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792), invariant=1)
    c.setFont("Helvetica", 9)
    c.drawString(46, 740, header)
    for col_x, lines in ((46, left), (300, right)):
        y = 715
        for ln in lines:
            c.drawString(col_x, y, ln)
            y -= 12
    c.showPage()
    c.save()
    return buf.getvalue()


TEXT_PAGE = ["SYNTHETIC PRODUCT LABEL", "PRECAUTIONARY STATEMENTS", "Keep out of reach of children.", "Wear gloves while mixing."]
