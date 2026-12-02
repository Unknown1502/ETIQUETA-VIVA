"""Exploration helper: dump guide PDF page text and table geometry (read-only)."""
import sys

import pdfplumber

path = sys.argv[1]
out = sys.argv[2]
with pdfplumber.open(path) as pdf, open(out, "w", encoding="utf-8") as fh:
    fh.write(f"pages={len(pdf.pages)}\n")
    for i, page in enumerate(pdf.pages, start=1):
        fh.write(f"\n===== PAGE {i} rects={len(page.rects)} lines={len(page.lines)} =====\n")
        fh.write((page.extract_text() or "") + "\n")
        tables = page.find_tables()
        for t in tables:
            fh.write(f"--- table bbox={tuple(round(v) for v in t.bbox)} rows={len(t.rows)}\n")
            for row in t.extract():
                fh.write(" || ".join((c or "").replace("\n", " / ") for c in row) + "\n")
