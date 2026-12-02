"""Label extraction classes, provenance, OCR boundary (DATA-009..011, SAFE-003). PDFs are SYNTHETIC (tests/pdfgen.py)."""

from __future__ import annotations

import pytest
from pdfgen import make_pdf

from ev_pipeline.extract.label import CLASSES, classify_statement, extract_label, report_dict
from ev_pipeline.extract.ocr import NullOcr, OcrPage
from ev_pipeline.pdf.textlayer import PageText, TextLayerReport
from ev_pipeline.segment.statements import Statement

BB = (72.0, 80.0, 400.0, 92.0)


def stmt(text: str, section: str = "PRECAUTIONARY", role: str = "STATEMENT", lines: list | None = None,
         ops: list[str] | None = None, conf: str = "HIGH") -> Statement:
    return Statement("L:p1:s1", "L", 1, BB, section, 1, 1, role, text, None, None, conf, ops or [], lines if lines is not None else [(1, 0, BB)])


# ------------------------------------------------------------------ classification rules
def test_clean_statement_is_extracted_and_nothing_else() -> None:
    assert classify_statement(stmt("Do not enter the treated area for 12 hours.")) == ("EXTRACTED", [])


@pytest.mark.parametrize(("text", "why"), [
    ("Do not breathe spray mist (cid:116) 5 ppm.", "glyph id"),
    ("Do not breathe spray \ufffd 5 ppm.", "glyph id"),
])
def test_unresolved_glyph_inside_text_is_suspected_incomplete(text: str, why: str) -> None:
    cls, reasons = classify_statement(stmt(text))
    assert cls == "SUSPECTED_INCOMPLETE" and why in reasons[0]


@pytest.mark.parametrize(("text", "needle"), [
    ("and wear gloves while mixing.", "lowercase"),
    ("Wear gloves while mixing and", "connecting word"),
    ("Wear gloves,", "connecting punctuation"),
    ("Wear gloves (nitrile or butyl.", "unbalanced"),
    ('Wear "chemical resistant gloves.', "unbalanced"),
    ("Gloves.", "single word"),
])
def test_signs_of_a_truncated_statement(text: str, needle: str) -> None:
    cls, reasons = classify_statement(stmt(text))
    assert cls == "SUSPECTED_INCOMPLETE" and any(needle in r for r in reasons), reasons


def test_a_signal_word_alone_is_a_complete_statement() -> None:
    assert classify_statement(stmt("DANGER", section="SIGNAL"))[0] == "EXTRACTED"


def test_two_columns_or_two_pages_is_ambiguous_layout() -> None:
    assert classify_statement(stmt("Wear gloves.", lines=[(1, 0, BB), (1, 1, BB)]))[0] == "AMBIGUOUS_LAYOUT"
    cls, reasons = classify_statement(stmt("Wear gloves.", lines=[(1, 0, BB), (2, 0, BB)]))
    assert cls == "AMBIGUOUS_LAYOUT" and "pages [1, 2]" in reasons[0]


def test_inferred_paragraph_break_or_low_confidence_is_ambiguous_layout() -> None:
    assert classify_statement(stmt("Wear gloves.", ops=["heuristic-break"]))[0] == "AMBIGUOUS_LAYOUT"
    assert classify_statement(stmt("Wear gloves.", conf="LOW"))[0] == "AMBIGUOUS_LAYOUT"


def test_out_of_guide_scope_and_unparsed_are_unresolved() -> None:
    assert classify_statement(stmt("Do not enter for 12 hours.", section="AG_USE"))[0] == "UNRESOLVED"
    assert classify_statement(stmt("x y z", role="UNPARSED"))[0] == "UNRESOLVED"


def test_a_glyph_id_outranks_layout_doubt() -> None:
    assert classify_statement(stmt("Wear (cid:12) gloves.", lines=[(1, 0, BB), (2, 1, BB)]))[0] == "SUSPECTED_INCOMPLETE"


def test_only_clean_statements_and_headers_are_matchable() -> None:
    from ev_pipeline.extract.label import ExtractedItem

    def item(role: str, cls: str, kind: str = "STATEMENT") -> ExtractedItem:
        return ExtractedItem("i", kind, 1, "PRECAUTIONARY", role, "x", cls)  # type: ignore[arg-type]

    assert item("HEADER", "EXTRACTED").matchable and item("STATEMENT", "EXTRACTED").matchable
    for cls in ("SUSPECTED_INCOMPLETE", "AMBIGUOUS_LAYOUT", "OCR_REQUIRED", "NON_SAFETY", "UNRESOLVED"):
        assert not item("STATEMENT", cls).matchable, cls
    assert not item("UNPARSED", "EXTRACTED").matchable
    assert not item("STATEMENT", "EXTRACTED", kind="PAGE").matchable


# ------------------------------------------------------------------ end to end on synthetic PDFs
SAFE_PAGE = [
    "PRECAUTIONARY STATEMENTS",
    "Do not enter the treated area for 12 hours.",
    "Wear gloves while mixing.",
    "Do not apply when wind speed exceeds 10 mph.",
]


def test_statements_keep_negation_numbers_units_and_carry_line_provenance() -> None:
    ex = extract_label(make_pdf([SAFE_PAGE]), "SYN-1")
    texts = [i.text for i in ex.items if i.kind == "STATEMENT" and i.role == "STATEMENT"]
    assert texts == ["Do not enter the treated area for 12 hours.", "Wear gloves while mixing.", "Do not apply when wind speed exceeds 10 mph."]
    for it in ex.items:
        if it.role == "STATEMENT":
            assert it.cls == "EXTRACTED" and it.matchable and it.page == 1 and it.section_id == "PRECAUTIONARY"
            assert it.lines and all(p == 1 and len(bb) == 4 for p, _c, bb in it.lines)
    assert ex.complete and ex.unreadable_pages == [] and ex.sha256


def test_image_only_page_becomes_an_ocr_required_item_and_the_label_is_incomplete() -> None:
    ex = extract_label(make_pdf([SAFE_PAGE, None]), "SYN-2")
    (page_item,) = [i for i in ex.items if i.kind == "PAGE"]
    assert page_item.cls == "OCR_REQUIRED" and page_item.page == 2 and not page_item.matchable
    assert any("no OCR engine" in r for r in page_item.reasons) and page_item.ocr is None
    assert not ex.complete and ex.unreadable_pages == [2]
    assert ex.counts()["OCR_REQUIRED"] == 1


class MockOcr:
    name = "mock"

    def ocr_page(self, pdf_bytes: bytes, page: int) -> OcrPage:
        return OcrPage(page, "SYNTHETIC OCR TEXT Do not enter for 12 hours", 0.91, "mock")


def test_ocr_text_stays_unverified_and_unmatchable() -> None:
    ex = extract_label(make_pdf([None]), "SYN-3", ocr=MockOcr())
    (it,) = ex.items
    assert it.cls == "OCR_REQUIRED" and it.ocr is not None and it.ocr["verified"] is False and it.ocr["engine"] == "mock"
    assert not it.matchable and it.text == "", "OCR text is held apart from the statement text"
    assert any("unverified" in r for r in it.reasons)


def test_null_ocr_never_returns_text() -> None:
    from ev_pipeline.extract.ocr import OcrUnavailable

    with pytest.raises(OcrUnavailable):
        NullOcr().ocr_page(b"%PDF", 1)


def test_glyph_id_page_is_not_segmented_as_text() -> None:
    data = make_pdf([SAFE_PAGE, SAFE_PAGE])
    fake = TextLayerReport([PageText(1, "TEXT", 900, 0, 0.0), PageText(2, "GLYPH_IDS", 3000, 1, 0.97)])
    ex = extract_label(data, "SYN-4", probe=lambda _b: fake)
    assert {i.page for i in ex.items if i.kind == "STATEMENT"} == {1}, "page 2 text must not become statements"
    (pg,) = [i for i in ex.items if i.kind == "PAGE"]
    assert pg.page == 2 and pg.cls == "OCR_REQUIRED" and "glyph ids" in pg.reasons[0]
    assert ex.unreadable_pages == [2] and not ex.complete


def test_acceptance_letter_page_is_non_safety() -> None:
    letter = ["Subject: Notice of Pesticide Registration", "Dear Sir or Madam:", "Sincerely,"]
    ex = extract_label(make_pdf([letter, SAFE_PAGE]), "SYN-5")
    pages = {i.page: i for i in ex.items if i.kind == "PAGE"}
    assert pages[1].cls == "NON_SAFETY" and 2 not in pages
    assert ex.complete


def test_report_counts_add_up_and_name_the_unreadable_pages() -> None:
    ex = extract_label(make_pdf([SAFE_PAGE, None]), "SYN-6")
    rep = report_dict(ex)
    assert sum(rep["counts"].values()) == len(ex.items) and set(rep["counts"]) == set(CLASSES)
    assert rep["unreadablePages"] == [2] and rep["complete"] is False and rep["pageKinds"] == {"TEXT": 1, "NO_TEXT": 1, "GLYPH_IDS": 0}
    assert rep["matchableStatements"] == 4  # three statements and the PRECAUTIONARY STATEMENTS header
