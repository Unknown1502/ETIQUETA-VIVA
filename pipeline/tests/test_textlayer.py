"""Text-layer detection (DATA-009): image-only and glyph-id pages must be named, never returned as empty or garbage text.

Real-label finding that motivated these tests: label 061842-00055-20250729 has image-only pages 3 and 14, and pages 4, 13 and 15
whose "text" is thousands of raw `(cid:N)` glyph ids. The PDFs below are SYNTHETIC.
"""

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pdfgen import TEXT_PAGE, make_pdf

from ev_pipeline.pdf.textlayer import CID_RATIO_LIMIT, MIN_CHARS, NotAPdf, cid_ratio, classify_page, text_layer_report


def test_text_pdf_is_all_text() -> None:
    rep = text_layer_report(make_pdf([TEXT_PAGE, TEXT_PAGE]))
    assert rep.n_pages == 2 and rep.fully_text and rep.has_text_layer and rep.ocr_required_pages == []


def test_image_only_page_is_no_text_with_an_image_present() -> None:
    rep = text_layer_report(make_pdf([None]))
    (p,) = rep.pages
    assert p.kind == "NO_TEXT" and p.n_chars == 0 and p.n_images == 1
    assert not rep.has_text_layer and rep.ocr_required_pages == [1]


def test_mixed_document_reports_exactly_the_unreadable_pages() -> None:
    rep = text_layer_report(make_pdf([TEXT_PAGE, None, TEXT_PAGE, None]))
    assert [p.kind for p in rep.pages] == ["TEXT", "NO_TEXT", "TEXT", "NO_TEXT"]
    assert rep.ocr_required_pages == [2, 4] and rep.has_text_layer and not rep.fully_text


def test_page_with_a_few_stray_characters_is_not_treated_as_text() -> None:
    rep = text_layer_report(make_pdf([["p. 3"]]))
    assert rep.pages[0].n_chars < MIN_CHARS and rep.pages[0].kind == "NO_TEXT"


def test_non_pdf_bytes_raise_not_a_pdf() -> None:
    with pytest.raises(NotAPdf):
        text_layer_report(b"<html>not a pdf</html>")


def test_empty_report_is_not_fully_text() -> None:
    from ev_pipeline.pdf.textlayer import TextLayerReport

    assert not TextLayerReport().fully_text and not TextLayerReport().has_text_layer


# ------------------------------------------------------------------ glyph ids
def test_glued_glyph_ids_are_counted_by_characters_not_words() -> None:
    glued = "(cid:145)(cid:90)(cid:2)(cid:45)(cid:1)(cid:57)(cid:146)"  # real shape from the live label: ids with no spaces
    assert cid_ratio([glued, glued]) == 1.0


def test_ordinary_text_with_a_bullet_glyph_is_not_flagged() -> None:
    words = ["(cid:121)"] + "Wear long-sleeved shirt and long pants and shoes plus socks".split()
    assert 0 < cid_ratio(words) < CID_RATIO_LIMIT  # the glyph is counted, but one bullet never reaches the page-level limit
    assert classify_page(2000, cid_ratio(words * 40)) == "TEXT"  # a full page of bulleted lines stays TEXT


def test_no_words_gives_zero_ratio() -> None:
    assert cid_ratio([]) == 0.0


@pytest.mark.parametrize(("n", "ratio", "kind"), [(0, 0.0, "NO_TEXT"), (MIN_CHARS - 1, 0.0, "NO_TEXT"), (2000, 0.0, "TEXT"),
                                                  (2000, 0.49, "TEXT"), (2000, 0.5, "GLYPH_IDS"), (2000, 1.0, "GLYPH_IDS"),
                                                  (MIN_CHARS - 1, 1.0, "NO_TEXT")])
def test_page_kind_boundaries(n: int, ratio: float, kind: str) -> None:
    assert classify_page(n, ratio) == kind


@given(st.lists(st.text(max_size=40), max_size=30))
def test_cid_ratio_is_always_a_probability(words: list[str]) -> None:
    assert 0.0 <= cid_ratio(words) <= 1.0
