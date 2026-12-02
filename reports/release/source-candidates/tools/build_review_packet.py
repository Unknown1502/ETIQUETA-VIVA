"""Build a human-review packet for one bilingual label PDF.

Writes (into out_dir):
  source.pdf copy, metadata.json, paragraphs.csv (verbatim extraction, per page and column),
  section-candidates.csv (heading pairs proposed by order of appearance; every row HUMAN_REVIEW_REQUIRED),
  pages/page-NN.png (images for the reviewer: the review is done against the page image, not the extraction).
No Spanish is typed by hand anywhere: every Spanish string in the outputs is copied from the PDF text layer.
"""
import csv, hashlib, json, re, shutil, sys
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium

ES = set("de la el los las con para si en una por del al no que se su sus o y".split())
EN = set("the of and to with for if in a by not that or do be is are this".split())


def lang_of(text):
    words = re.findall(r"[a-záéíóúñü]+", text.lower())
    es, en = sum(w in ES for w in words), sum(w in EN for w in words)
    if es + en < 3:
        return "UNDETERMINED"
    return "es" if es > en else "en"


def paragraphs(page, column_split):
    words = page.extract_words(use_text_flow=False, keep_blank_chars=False)
    mid = page.width / 2
    cols = {"left": [], "right": []} if column_split else {"full": []}
    for w in words:
        key = ("left" if (w["x0"] + w["x1"]) / 2 < mid else "right") if column_split else "full"
        cols[key].append(w)
    out = []
    for col, ws in cols.items():
        lines = {}
        for w in ws:
            lines.setdefault(round(w["top"] / 3), []).append(w)
        rows = []
        for k in sorted(lines):
            lw = sorted(lines[k], key=lambda w: w["x0"])
            rows.append((min(w["top"] for w in lw), max(w["bottom"] for w in lw), " ".join(w["text"] for w in lw)))
        para, last_bottom = [], None
        for top, bottom, text in rows:
            if last_bottom is not None and top - last_bottom > 6 and para:
                out.append((col, para)); para = []
            para.append((top, text)); last_bottom = bottom
        if para:
            out.append((col, para))
    return out


def main(pdf_path, out_dir, label_id, pages_spec, split_pages_spec, meta_json):
    out = Path(out_dir); (out / "pages").mkdir(parents=True, exist_ok=True)
    src = Path(pdf_path); data = src.read_bytes()
    assert data[:5] == b"%PDF-" and b"%%EOF" in data[-1024:], "not a complete PDF"
    shutil.copyfile(src, out / f"{label_id}.pdf")
    pages = [int(x) for x in pages_spec.split(",")]
    split_pages = {int(x) for x in split_pages_spec.split(",") if x}
    meta = json.loads(Path(meta_json).read_text(encoding="utf-8"))
    meta.update({"labelFileId": label_id, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                 "pagesReviewed": pages, "columnSplitPages": sorted(split_pages),
                 "extraction": "pdfplumber extract_words; lines grouped by y; paragraphs split on >6pt gaps; "
                               "column split at page mid-x where listed; language guessed from function words"})
    rows, heads = [], []
    with pdfplumber.open(src) as pdf:
        meta["pageCount"] = len(pdf.pages)
        for p in pages:
            page = pdf.pages[p - 1]
            for n, (col, para) in enumerate(paragraphs(page, p in split_pages), 1):
                text = " ".join(t for _, t in para)
                lang = lang_of(text)
                pid = f"{label_id}-p{p:02d}-{col}-{n:02d}"
                rows.append({"paragraphId": pid, "page": p, "column": col, "langGuess": lang,
                             "hasUnmappedGlyphs": "(cid:" in text, "textVerbatim": text,
                             "status": "HUMAN_REVIEW_REQUIRED"})
                first = para[0][1].strip()
                if 4 <= len(first) <= 60 and first.upper() == first and re.search(r"[A-ZÁÉÍÓÚÑ]{4}", first) and "(cid:" not in first:
                    heads.append({"page": p, "column": col, "lang": lang, "heading": first, "paragraphId": pid})
    with open(out / "paragraphs.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    en_h = [h for h in heads if h["lang"] == "en"]; es_h = [h for h in heads if h["lang"] == "es"]
    with open(out / "section-candidates.csv", "w", newline="", encoding="utf-8") as f:
        fields = ["candidateId", "enParagraphId", "enPage", "enHeading", "esParagraphId", "esPage", "esHeading",
                  "proposedBy", "status", "reviewerName", "reviewerQualification", "decision",
                  "disagreementNote", "secondReviewerName", "secondDecision", "decidedAt"]
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader()
        for i in range(max(len(en_h), len(es_h))):
            e = en_h[i] if i < len(en_h) else {}; s = es_h[i] if i < len(es_h) else {}
            w.writerow({"candidateId": f"{label_id}-C{i + 1:02d}", "enParagraphId": e.get("paragraphId", ""),
                        "enPage": e.get("page", ""), "enHeading": e.get("heading", ""),
                        "esParagraphId": s.get("paragraphId", ""), "esPage": s.get("page", ""),
                        "esHeading": s.get("heading", ""), "proposedBy": "order-of-appearance (machine, unverified)",
                        "status": "HUMAN_REVIEW_REQUIRED"})
    doc = pdfium.PdfDocument(str(src))
    for p in pages:
        doc[p - 1].render(scale=2.0).to_pil().save(out / "pages" / f"page-{p:02d}.png")
    counts = {}
    for r in rows:
        counts[r["langGuess"]] = counts.get(r["langGuess"], 0) + 1
    meta["paragraphCounts"] = counts
    meta["paragraphsWithUnmappedGlyphs"] = sum(r["hasUnmappedGlyphs"] for r in rows)
    meta["headingCandidates"] = {"en": len(en_h), "es": len(es_h)}
    (out / "metadata.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: meta[k] for k in ("labelFileId", "bytes", "sha256", "pageCount", "paragraphCounts",
                                            "paragraphsWithUnmappedGlyphs", "headingCandidates")}, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:7])
