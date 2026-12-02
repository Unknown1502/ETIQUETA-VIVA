"""N2 statement-level source evidence: cell boxes, word-box unions, crops, hashes and document provenance.

Synthetic PDFs carry English-only placeholders and `[SYNTHETIC-ES-*]` markers, never real Spanish. The real Paraquat evidence in
data/source-evidence is read only (the session guard in conftest.py fails the run if any test changes it).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pdfplumber
import pytest
from pdfgen import make_pdf
from reportlab.pdfgen import canvas
from test_translate_gate import GUIDE, LABEL_SHA, package

from ev_pipeline.evidence.bbox import problem, safe_crop_box, union
from ev_pipeline.evidence.build import build_from, build_paraquat, manifest_problems, worker_evidence, worker_evidence_problems
from ev_pipeline.evidence.locate import TABLE_CELL, WORD_UNION, checked, page_words, table_row_regions, word_union_region
from ev_pipeline.release.accepted_catalog import PARAQUAT_ID, PARAQUAT_SHA
from ev_pipeline.translate.package import content_hash, validate_package, worker_may_open_label_document

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "data" / "source-evidence" / PARAQUAT_ID
PACKET = ROOT / "reports" / "release" / "source-candidates" / PARAQUAT_ID
PDF = ROOT / "benchmark" / "g1" / "corpus" / "pdfs" / f"{PARAQUAT_ID}.pdf"
SUPPLEMENT = f"{PARAQUAT_ID}-supplement-2018-08-31"
MAIN = f"{PARAQUAT_ID}-main-2022-08-24"

# A ruled two-column table: (English cell text, second-language marker) per row; rows 1 and 2 repeat the same pair.
CELLS = [("SYNTHETIC KEEP DRY.", "[SYNTHETIC-ES-ROW-A]"), ("SYNTHETIC KEEP DRY.", "[SYNTHETIC-ES-ROW-A]"), ("SYNTHETIC CLOSE THE LID.", "[SYNTHETIC-ES-ROW-C]")]
X = (72.0, 300.0, 528.0)
TOPS = (100.0, 150.0, 200.0, 250.0)


def table_pdf() -> bytes:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792), invariant=1)
    c.setLineWidth(1)
    for top in TOPS:
        c.line(X[0], 792 - top, X[2], 792 - top)
    for x in X:
        c.line(x, 792 - TOPS[0], x, 792 - TOPS[-1])
    c.setFont("Helvetica", 9)
    for i, (en, es) in enumerate(CELLS):
        c.drawString(X[0] + 6, 792 - TOPS[i] - 20, en)
        c.drawString(X[1] + 6, 792 - TOPS[i] - 20, es)
    c.showPage()
    c.save()
    return buf.getvalue()


def _rows(*, mismatch_last: bool = False) -> list[dict[str, str]]:
    rows = []
    for i, (en, es) in enumerate(CELLS, 1):
        rows.append({"pairId": f"SYN-p01-T1-R{i:02d}", "page": "1", "table": "1", "row": str(i), "status": "HUMAN_REVIEW_REQUIRED",
                     "enTextVerbatim": en if not (mismatch_last and i == len(CELLS)) else "SYNTHETIC TEXT THAT IS NOT IN THIS CELL.",
                     "esTextVerbatim": es})
    return rows


@pytest.fixture
def table_file(tmp_path: Path) -> tuple[Path, str]:
    path = tmp_path / "table.pdf"
    path.write_bytes(table_pdf())
    return path, hashlib.sha256(path.read_bytes()).hexdigest()


def _docs(sha: str) -> list[dict[str, Any]]:
    return [{"documentId": "SYN-main", "kind": "MAIN_LABEL_FILE", "documentDate": "2026-01-01", "pageRange": [1, 1], "sha256": sha}]


# ------------------------------------------------------------------ geometry and location
def test_table_rows_give_separate_english_and_spanish_cell_boxes(table_file: tuple[Path, str]) -> None:
    with pdfplumber.open(table_file[0]) as pdf:
        page = pdf.pages[0]
        for i, (en, es) in enumerate(CELLS, 1):
            en_region, es_region = table_row_regions(page, 1, i, en, es)
            assert (en_region.bbox_status, es_region.bbox_status, en_region.method, es_region.method) == ("OK", "OK", TABLE_CELL, TABLE_CELL)
            assert en_region.bbox == pytest.approx((X[0], TOPS[i - 1], X[1], TOPS[i]), abs=1.0)
            assert es_region.bbox == pytest.approx((X[1], TOPS[i - 1], X[2], TOPS[i]), abs=1.0)
            for box in (en_region.bbox, es_region.bbox):
                assert box is not None and problem(box, float(page.width), float(page.height)) is None


def test_a_row_whose_cell_text_differs_or_does_not_exist_is_unavailable(table_file: tuple[Path, str]) -> None:
    with pdfplumber.open(table_file[0]) as pdf:
        page = pdf.pages[0]
        en, es = table_row_regions(page, 1, 3, "SYNTHETIC TEXT THAT IS NOT IN THIS CELL.", CELLS[2][1])
        assert (en.bbox_status, en.reason, en.bbox) == ("UNAVAILABLE", "CELL_TEXT_MISMATCH", None) and es.bbox_status == "OK"
        assert table_row_regions(page, 1, 9, *CELLS[0])[0].reason == "ROW_NOT_FOUND"
        assert table_row_regions(page, 4, 1, *CELLS[0])[0].reason == "TABLE_NOT_FOUND"


def test_non_table_statement_box_is_the_union_of_its_own_word_boxes() -> None:
    lines = ["SYNTHETIC LABEL", "Keep out of reach of children.", "Wear gloves while mixing."]
    with pdfplumber.open(io.BytesIO(make_pdf([lines]))) as pdf:
        page = pdf.pages[0]
        words = page_words(page)
        region = word_union_region(words, lines[1], float(page.width), float(page.height))
        mine = [w for w in words if w.text in lines[1].split() and abs(w.top - words[2].top) < 1]
        assert region.bbox_status == "OK" and region.method == WORD_UNION
        assert region.bbox == pytest.approx(union((w.x0, w.top, w.x1, w.bottom) for w in mine), abs=0.01)
        assert all(region.bbox[0] <= w.x0 and w.x1 <= region.bbox[2] for w in mine)
        other = [w for w in words if w.text == "Wear"][0]
        assert region.bbox[3] <= other.top  # the next statement is not included
        assert word_union_region(words, "Do not eat.", float(page.width), float(page.height)).reason == "TEXT_NOT_FOUND"
    with pdfplumber.open(io.BytesIO(make_pdf([["Keep dry.", "Keep dry."]]))) as pdf:
        page = pdf.pages[0]
        assert word_union_region(page_words(page), "Keep dry.", float(page.width), float(page.height)).reason == "TEXT_NOT_UNIQUE"


def test_boxes_must_lie_inside_the_media_box_and_never_be_a_full_page() -> None:
    assert problem((72, 80, 400, 92), 612, 792) is None
    assert problem((0, 0, 612, 792), 612, 792) == "FULL_PAGE"
    assert problem((10, 10, 640, 100), 612, 792) == "OUTSIDE_MEDIA_BOX"
    assert problem((72, 80, 72.5, 92), 612, 792) == "EMPTY"
    assert problem(None, 612, 792) == "NO_BOX"
    for box in ((0.0, 0.0, 612.0, 792.0), (5.0, 5.0, 610.0, 790.0)):
        region = checked(box, 612, 792, TABLE_CELL)
        assert (region.bbox_status, region.bbox, region.reason) == ("UNAVAILABLE", None, "FULL_PAGE")  # no silent full-page fallback


def test_crop_margin_is_clipped_where_it_would_take_in_the_neighbouring_cell() -> None:
    box = (72.0, 100.0, 300.0, 150.0)
    neighbour = (301.0, 110.0, 340.0, 120.0)
    assert safe_crop_box(box, [neighbour], 612, 792, 3.0) == pytest.approx((69.0, 97.0, 301.0, 153.0))
    assert safe_crop_box(box, [(80.0, 110.0, 120.0, 120.0)], 612, 792, 3.0) == pytest.approx((69.0, 97.0, 303.0, 153.0))  # own word
    assert safe_crop_box(box, [(290.0, 110.0, 320.0, 120.0)], 612, 792, 3.0) is None  # a foreign word overlaps the cell itself


# ------------------------------------------------------------------ crops and the manifest (synthetic, tmp_path only)
def test_build_writes_non_empty_hash_verified_crops_for_every_occurrence(table_file: tuple[Path, str], tmp_path: Path) -> None:
    pdf_path, sha = table_file
    out = tmp_path / "evidence"
    manifest = build_from(pdf_path, sha, _rows(), _docs(sha), out, label_file_id="SYN", inputs={})
    assert manifest["counts"] == {"occurrences": 3, "englishBoxOk": 3, "englishBoxUnavailable": 0, "spanishBoxOk": 3,
                                  "spanishBoxUnavailable": 0, "crops": 6, "pageImages": 1}
    for occ in manifest["occurrences"]:
        assert occ["sourceDocumentId"] == "SYN-main" and occ["containerFileSha256"] == sha and occ["pdfPageIndex"] == 0
        for side, folder in (("english", "en"), ("spanish", "es")):
            crop = occ[side]["crop"]
            data = (out / crop["path"]).read_bytes()
            assert crop["path"] == f"crops/{folder}/{occ['pairId']}.png" and data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) == crop["bytes"] > 0
            assert hashlib.sha256(data).hexdigest() == crop["sha256"]
        assert occ["english"]["workerPublishable"] is True and occ["spanish"]["workerPublishable"] is False
        page = (out / occ["pageImage"]["path"]).read_bytes()
        assert hashlib.sha256(page).hexdigest() == occ["pageImage"]["sha256"]
    text = (out / "evidence.json").read_text(encoding="utf-8")
    assert all(es not in text and en not in text for en, es in CELLS)  # hashes only, never the statement texts


def test_repeated_text_pairs_keep_separate_locations_and_crops(table_file: tuple[Path, str], tmp_path: Path) -> None:
    pdf_path, sha = table_file
    manifest = build_from(pdf_path, sha, _rows(), _docs(sha), tmp_path / "e", label_file_id="SYN", inputs={})
    first, second = manifest["occurrences"][0], manifest["occurrences"][1]
    assert (first["enSha256"], first["esSha256"]) == (second["enSha256"], second["esSha256"])
    assert first["english"]["bbox"] != second["english"]["bbox"] and first["english"]["crop"]["path"] != second["english"]["crop"]["path"]


def test_unavailable_box_produces_no_crop_and_no_full_page_substitute(table_file: tuple[Path, str], tmp_path: Path) -> None:
    pdf_path, sha = table_file
    out = tmp_path / "e"
    manifest = build_from(pdf_path, sha, _rows(mismatch_last=True), _docs(sha), out, label_file_id="SYN", inputs={})
    last = manifest["occurrences"][2]
    assert (last["english"]["bboxStatus"], last["english"]["bbox"], last["english"]["crop"]) == ("UNAVAILABLE", None, None)
    assert not (out / "crops" / "en" / f"{last['pairId']}.png").exists()
    ev = worker_evidence(last, "evidence/SYN", page_image_allowed=True)
    assert (ev["bboxStatus"], ev["bbox"], ev["cropPath"], ev["cropSha256"], ev["reason"]) == ("UNAVAILABLE", None, None, None, "CELL_TEXT_MISMATCH")
    assert ev["pageImagePath"] == "evidence/SYN/pages/page-01.png"  # a non-bilingual full page stays available as context, unmarked


def test_build_refuses_a_pdf_whose_hash_differs(table_file: tuple[Path, str], tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="hash"):
        build_from(table_file[0], "0" * 64, _rows(), _docs("0" * 64), tmp_path / "e", label_file_id="SYN", inputs={})


# ------------------------------------------------------------------ worker package contract (English-only evidence)
def _package_with_evidence(**override: Any) -> dict[str, Any]:
    pkg = package()
    pkg["product"]["sourceDocuments"] = [{"schemaVersion": "1.0.0", "documentId": "SYN-main", "kind": "MAIN_LABEL_FILE", "labelFileId": pkg["label"]["labelFileId"],
                                          "productId": "61842-55", "documentDate": "2025-07-29", "pageRange": [1, 2], "sourceUrl": "https://example.invalid/x.pdf",
                                          "containerSha256": LABEL_SHA, "containerBytes": 1234, "workerAccess": "ALLOWED", "provenanceNote": "SYNTHETIC"}]
    evidence = {"lang": "en", "bboxStatus": "OK", "method": WORD_UNION, "reason": None, "documentId": "SYN-main", "containerSha256": LABEL_SHA,
                "pageNumber": 1, "pdfPageIndex": 0, "printedPage": None, "pageSize": [612.0, 792.0], "bbox": [72.0, 80.0, 400.0, 92.0],
                "cropPath": "evidence/SYN/crops/en/s1.png", "cropSha256": "b" * 64, "pageImagePath": "evidence/SYN/pages/page-01.png", "pageImageSha256": "c" * 64}
    evidence.update(override)
    pkg["statements"][0]["evidence"] = evidence
    pkg["contentHash"] = content_hash(pkg)
    return pkg


def _codes(pkg: dict[str, Any]) -> set[str]:
    return {p.code for p in validate_package(pkg, GUIDE)}


def test_worker_package_accepts_english_evidence_and_rejects_unsafe_evidence() -> None:
    assert validate_package(_package_with_evidence(), GUIDE) == []
    assert "EVIDENCE_BBOX" in _codes(_package_with_evidence(bbox=[0.0, 0.0, 612.0, 792.0]))
    assert "EVIDENCE_BBOX" in _codes(_package_with_evidence(bbox=[500.0, 80.0, 700.0, 92.0]))
    assert "EVIDENCE_FALLBACK" in _codes(_package_with_evidence(bboxStatus="UNAVAILABLE", reason="X"))  # box/crop kept
    assert "EVIDENCE_LANGUAGE" in _codes(_package_with_evidence(lang="es"))
    assert "EVIDENCE_DOCUMENT" in _codes(_package_with_evidence(documentId="OTHER"))
    assert "EVIDENCE_DOCUMENT" in _codes(_package_with_evidence(containerSha256="d" * 64))
    assert "EVIDENCE_CROP" in _codes(_package_with_evidence(cropPath="../escape.png"))
    ok_unavailable = _package_with_evidence(bboxStatus="UNAVAILABLE", reason="CELL_TEXT_MISMATCH", bbox=None, cropPath=None, cropSha256=None)
    assert validate_package(ok_unavailable, GUIDE) == []


DERIVED_SHA = "f" * 64  # SYNTHETIC hash of a derived page-range extract (a different file from the container)


def _bilingual(pkg: dict[str, Any], *, derived: bool = True) -> dict[str, Any]:
    """The container also holds a reviewer-only bilingual document. With `derived`, the offline document is a derived
    page-range extract with its own hash (N4); without it, the offline document is the container itself."""
    pkg["product"]["sourceDocuments"][0].update({"kind": "BILINGUAL_SUPPLEMENTAL_MATERIAL", "workerAccess": "REVIEWER_ONLY"})
    if derived:
        pkg["label"].update({"documentSha256": DERIVED_SHA, "documentKind": "DERIVED_PAGE_EXTRACT", "documentParentSha256": pkg["label"]["sha256"],
                             "documentPageRange": [2, 2], "documentDisclosure": "SYNTHETIC derived extract"})
    pkg["contentHash"] = content_hash(pkg)
    return pkg


def test_worker_package_rejects_spanish_crops_and_bilingual_full_page_images() -> None:
    assert "EVIDENCE_LANGUAGE" in _codes(_package_with_evidence(cropPath="evidence/SYN/crops/es/s1.png"))
    assert "EVIDENCE_REVIEWER_ONLY_PAGE" in _codes(_bilingual(_package_with_evidence()))
    english_only = _bilingual(_package_with_evidence(pageImagePath=None, pageImageSha256=None))
    assert validate_package(english_only, GUIDE) == []  # English crop of a bilingual page, with no full page: allowed


def test_worker_may_open_a_derived_extract_but_never_the_container_that_holds_the_pending_bilingual_supplement() -> None:
    assert worker_may_open_label_document(_package_with_evidence()) is True  # separate main label container
    container = _bilingual(_package_with_evidence(pageImagePath=None, pageImageSha256=None), derived=False)
    assert worker_may_open_label_document(container) is False
    assert "COMPOSITE_DOCUMENT" in _codes(container)  # N4: such a package is rejected outright
    assert worker_may_open_label_document(_bilingual(_package_with_evidence())) is True
    index = json.loads((ROOT / "app" / "public" / "data" / "index.json").read_text(encoding="utf-8"))
    label = next(p for p in index["products"] if p["productId"] == "87290-35")["labels"][0]
    committed = json.loads((ROOT / "app" / "public" / "data" / label["path"]).read_text(encoding="utf-8"))
    assert committed["label"]["documentKind"] == "DERIVED_PAGE_EXTRACT" and committed["label"]["documentSha256"] != PARAQUAT_SHA
    assert worker_may_open_label_document(committed) is True  # the committed Paraquat package offers the pages 1-40 extract only
    as_container = {**committed, "label": {**committed["label"], "documentSha256": PARAQUAT_SHA}}
    assert worker_may_open_label_document(as_container) is False


def test_derived_extract_label_and_source_documents_fail_closed() -> None:
    def codes(change: Any) -> set[str]:
        pkg = _bilingual(_package_with_evidence(pageImagePath=None, pageImageSha256=None))
        change(pkg)
        pkg["contentHash"] = content_hash(pkg)
        return _codes(pkg)

    assert codes(lambda p: None) == set()
    assert "LABEL_DOCUMENT" in codes(lambda p: p["label"].update(documentSha256=p["label"]["sha256"]))  # reuses the container hash
    assert "LABEL_DOCUMENT" in codes(lambda p: p["label"].pop("documentDisclosure"))
    assert "LABEL_DOCUMENT" in codes(lambda p: p["label"].update(documentParentSha256="d" * 64))
    assert "LABEL_DOCUMENT" in codes(lambda p: p["label"].update(documentPageRange=[0, 40]))
    assert "LABEL_DOCUMENT" in codes(lambda p: p["label"].update(documentKind="ORIGINAL"))
    doc = lambda p: p["product"]["sourceDocuments"][0]  # noqa: E731
    assert "SOURCE_DOCUMENT" in codes(lambda p: doc(p).update(sha256=doc(p).pop("containerSha256")))  # unnamed hash: ambiguous
    assert "SOURCE_DOCUMENT" in codes(lambda p: doc(p).pop("workerAccess"))


def test_worker_evidence_from_the_real_manifest_is_english_crop_only() -> None:
    manifest = _manifest()
    docs = {d["documentId"]: d for d in manifest["documents"]}
    statements = [{"id": o["pairId"], "evidence": worker_evidence(o, f"evidence/{PARAQUAT_ID}",
                                                               page_image_allowed=docs[o["sourceDocumentId"]]["workerAccess"] != "REVIEWER_ONLY")}
                  for o in manifest["occurrences"]]
    assert worker_evidence_problems(statements, manifest) == []
    assert all(s["evidence"]["pageImagePath"] is None and s["evidence"]["pageImageSha256"] is None for s in statements)
    assert all("/crops/en/" in s["evidence"]["cropPath"] for s in statements)
    first = manifest["occurrences"][0]
    spanish = {"id": "x", "evidence": {**statements[0]["evidence"], "cropSha256": first["spanish"]["crop"]["sha256"]}}
    page = {"id": "y", "evidence": {**statements[0]["evidence"], "pageImagePath": "p", "pageImageSha256": first["pageImage"]["sha256"]}}
    assert [p.split(": ", 1)[1] for p in worker_evidence_problems([spanish, page], manifest)] == [
        "Spanish evidence crop in a worker package", "reviewer-only (bilingual) full-page image in a worker package"]


# ------------------------------------------------------------------ the real Paraquat evidence (read only)
def _manifest() -> dict[str, Any]:
    return json.loads((EVIDENCE / "evidence.json").read_text(encoding="utf-8"))


def _packet_rows() -> list[dict[str, str]]:
    with (PACKET / "row-candidates.csv").open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_paraquat_evidence_keeps_all_35_occurrences_pending_and_at_their_own_locations() -> None:
    manifest, rows = _manifest(), _packet_rows()
    occ = manifest["occurrences"]
    assert [o["pairId"] for o in occ] == [r["pairId"] for r in rows] and len(occ) == 35
    assert {o["reviewStatus"] for o in occ} == {"HUMAN_REVIEW_REQUIRED"}
    assert len({(o["pageNumber"], o["table"], o["row"]) for o in occ}) == 35
    assert all((o["pageNumber"], o["table"], o["row"]) == (int(r["page"]), int(r["table"]), int(r["row"])) for o, r in zip(occ, rows, strict=True))
    by_text: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for o in occ:
        by_text.setdefault((o["enSha256"], o["esSha256"]), []).append(o)
    repeated = [group for group in by_text.values() if len(group) > 1]
    assert len(repeated) == 3 and all(len(group) == 2 for group in repeated)
    for a, b in repeated:
        assert (a["pageNumber"], a["english"]["bbox"]) != (b["pageNumber"], b["english"]["bbox"])
        assert a["english"]["crop"]["path"] != b["english"]["crop"]["path"]


def test_paraquat_boxes_are_the_table_cells_inside_the_media_box_and_crops_match_their_hashes() -> None:
    manifest, rows = _manifest(), _packet_rows()
    assert manifest["counts"]["englishBoxOk"] + manifest["counts"]["englishBoxUnavailable"] == 35
    with pdfplumber.open(PDF) as pdf:
        for o, r in zip(manifest["occurrences"], rows, strict=True):
            page = pdf.pages[o["pdfPageIndex"]]
            en, es = table_row_regions(page, o["table"], o["row"], r["enTextVerbatim"], r["esTextVerbatim"])
            for side, region in (("english", en), ("spanish", es)):
                rec = o[side]
                if rec["bboxStatus"] != "OK":
                    assert rec["bbox"] is None and rec["crop"] is None
                    continue
                assert rec["method"] == TABLE_CELL and rec["bbox"] == list(region.bbox)
                assert problem(tuple(rec["bbox"]), float(page.width), float(page.height)) is None
                data = (EVIDENCE / rec["crop"]["path"]).read_bytes()
                assert len(data) == rec["crop"]["bytes"] > 0 and hashlib.sha256(data).hexdigest() == rec["crop"]["sha256"]
            assert o["english"]["bbox"] != o["spanish"]["bbox"]
    for page in manifest["pages"]:
        assert hashlib.sha256((EVIDENCE / page["path"]).read_bytes()).hexdigest() == page["sha256"]


def test_paraquat_evidence_points_to_the_supplement_and_both_documents_keep_independent_provenance() -> None:
    manifest = _manifest()
    assert hashlib.sha256(PDF.read_bytes()).hexdigest() == PARAQUAT_SHA == manifest["containerFileSha256"]
    assert {o["sourceDocumentId"] for o in manifest["occurrences"]} == {SUPPLEMENT}
    assert all(o["containerFileSha256"] == PARAQUAT_SHA and 41 <= o["pageNumber"] <= 49 for o in manifest["occurrences"])
    docs = {d["documentId"]: d for d in manifest["documents"]}
    main, supplement = docs[MAIN], docs[SUPPLEMENT]
    assert (main["kind"], main["documentDate"], main["container"]["pageRange"], main["approvalNotationDate"], main["workerAccess"]) == (
        "MAIN_LABEL_FILE", "2022-08-24", [1, 40], None, "ALLOWED")
    assert (supplement["kind"], supplement["documentDate"], supplement["container"]["pageRange"], supplement["approvalNotationDate"],
            supplement["workerAccess"]) == ("BILINGUAL_SUPPLEMENTAL_MATERIAL", "2018-08-31", [41, 49], "2018-11-14", "REVIEWER_ONLY")
    assert main["container"]["sha256"] == supplement["container"]["sha256"] == PARAQUAT_SHA  # one PPLS file, labelled as the container
    assert main["container"]["fileName"] == f"{PARAQUAT_ID}.pdf" and main["container"]["pageCount"] == 49
    for d in (main, supplement):
        digest = d["pageContentDigest"]
        assert (digest["algorithm"], digest["version"], digest["role"], digest["isOriginalFileHash"]) == (
            "ev-page-content-sha256", 1, "DERIVED_SECONDARY_IDENTIFIER", False)
        assert digest["sha256"] != PARAQUAT_SHA and digest["pages"] == d["container"]["pageRange"]
        assert (d["separateOriginalFile"]["status"], d["separateOriginalFile"]["sha256"]) == ("NOT_AVAILABLE", None)  # nothing fabricated
    assert main["pageContentDigest"]["sha256"] != supplement["pageContentDigest"]["sha256"]
    candidates = supplement["separateOriginalFile"]["candidates"]
    assert [(c["pdffile"], c["acceptedDate"], c["retrieved"], c["sha256"]) for c in candidates] == [("087290-00035-20181114.pdf", "2018-11-14", False, None)]
    assert main["separateOriginalFile"]["candidates"] == []
    assert manifest_problems(manifest, PDF, EVIDENCE) == []  # container hash, page ranges, digests and crop files all re-derive


def test_paraquat_evidence_contains_no_statement_text_and_spanish_crops_are_not_worker_publishable() -> None:
    manifest, text = _manifest(), (EVIDENCE / "evidence.json").read_text(encoding="utf-8")
    for r in _packet_rows():
        assert r["esTextVerbatim"] not in text
    assert all(o["spanish"]["workerPublishable"] is False and o["english"]["workerPublishable"] is True for o in manifest["occurrences"])
    assert all(o["spanish"]["crop"] is None or o["spanish"]["crop"]["path"].startswith("crops/es/") for o in manifest["occurrences"])
    for o in manifest["occurrences"]:
        ev = worker_evidence(o, f"evidence/{PARAQUAT_ID}", page_image_allowed=False)
        assert ev["lang"] == "en" and "crops/es/" not in json.dumps(ev) and ev["pageImagePath"] is None


def test_paraquat_evidence_rebuilds_byte_identically(tmp_path: Path) -> None:
    rebuilt = build_paraquat(ROOT, tmp_path / "e")
    assert rebuilt["manifestSha256"] == _manifest()["manifestSha256"]
