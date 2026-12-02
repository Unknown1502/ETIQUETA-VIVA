"""Propose English-Spanish pairs from bordered two-column bilingual tables (one pair per table row).
Cell text is copied verbatim from the PDF text layer; '(cid:N)' tokens are kept as extracted and flagged.
Every pair is a machine proposal with status HUMAN_REVIEW_REQUIRED."""
import csv, re, sys
import pdfplumber
sys.path.insert(0, sys.argv[4])
from build_review_packet import lang_of


def main(pdf_path, label_id, pages_spec, _scripts_dir, out_csv):
    out, skipped = [], 0
    with pdfplumber.open(pdf_path) as pdf:
        for p in [int(x) for x in pages_spec.split(",")]:
            for t_i, table in enumerate(pdf.pages[p - 1].find_tables(), 1):
                for r_i, row in enumerate(table.extract(), 1):
                    cells = [c for c in row if c is not None and re.sub(r"\(cid:\d+\)", "", c).strip()]
                    if len(cells) != 2:
                        skipped += 1; continue
                    en, es = (c.replace("\n", " ").strip() for c in cells)
                    if not en and not es:
                        continue
                    out.append({"pairId": f"{label_id}-p{p:02d}-T{t_i}-R{r_i:02d}", "page": p, "table": t_i, "row": r_i,
                                "enLangGuess": lang_of(en), "esLangGuess": lang_of(es),
                                "enTextVerbatim": en, "esTextVerbatim": es,
                                "unmappedGlyphs": ("(cid:" in en) or ("(cid:" in es),
                                "proposedBy": "two-column table row (machine, unverified)",
                                "status": "HUMAN_REVIEW_REQUIRED", "reviewerName": "", "reviewerQualification": "",
                                "decision": "", "disagreementNote": "", "secondReviewerName": "",
                                "secondDecision": "", "decidedAt": ""})
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0])); w.writeheader(); w.writerows(out)
    by_page = {}
    for r in out:
        by_page[r["page"]] = by_page.get(r["page"], 0) + 1
    langs = sum(1 for r in out if r["enLangGuess"] == "en" and r["esLangGuess"] == "es")
    print(f"pairs={len(out)} en->es_detected={langs} rows_not_2_cells={skipped} by_page={by_page}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main(*sys.argv[1:6])
