"""Exploration helper: dump word geometry and table cell x-bounds for given guide pages."""
import sys

import pdfplumber

path, out, *pages = sys.argv[1:]
with pdfplumber.open(path) as pdf, open(out, "w", encoding="utf-8") as fh:
    for p in pages:
        page = pdf.pages[int(p) - 1]
        fh.write(f"\n===== PAGE {p} size={page.width}x{page.height}\n")
        for t in page.find_tables():
            xs = sorted({round(c[0]) for r in t.rows for c in r.cells if c} | {round(c[2]) for r in t.rows for c in r.cells if c})
            fh.write(f"table bbox={tuple(round(v) for v in t.bbox)} col_edges={xs}\n")
        for w in page.extract_words(extra_attrs=["fontname", "size"]):
            fh.write(f"{w['x0']:6.1f} {w['x1']:6.1f} {w['top']:6.1f} {w['bottom']:6.1f} {w['fontname'][-20:]:20s} {w['text']}\n")
