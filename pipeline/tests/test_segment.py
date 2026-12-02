"""Segmentation unit tests (task 0.7): sentence splitting, bullets, route cell, furniture. Requirements: 5.3-5.5."""

from __future__ import annotations

from ev_pipeline.pdf.extract import Line, PageData, Word
from ev_pipeline.segment.sections import detect_header
from ev_pipeline.segment.statements import is_caps_heading, parse_label, route_of, split_bullet, split_sentences


def w(text: str, x0: float, top: float, font: str = "Arial", size: float = 9.0) -> Word:
    return Word(text, x0, x0 + 5 * len(text), top, top + 9, font, size)


def line(words: list[Word], page: int = 3) -> Line:
    return Line(page, 0, words)


def page(n: int, lines: list[Line]) -> PageData:
    return PageData(n, 612, 792, 999, 1, lines)


def test_sentence_split_basic_and_abbreviations() -> None:
    assert split_sentences("Wash well. Rinse again.") == ["Wash well.", "Rinse again."]
    assert split_sentences("Use e.g. soap. Then rinse.") == ["Use e.g. soap.", "Then rinse."]
    assert split_sentences("Apply at 2.5 oz per acre. Wait.") == ["Apply at 2.5 oz per acre.", "Wait."]
    assert split_sentences("Contains X (see Reg. No. 12. Also Y) here. Next.") == ["Contains X (see Reg. No. 12. Also Y) here.", "Next."]


def test_sentence_split_never_drops_text() -> None:
    t = "A b c. D e f! G h i? j k l."
    assert " ".join(split_sentences(t)) == t


def test_header_detection() -> None:
    assert detect_header("FIRST AID") == "FIRST_AID"
    assert detect_header("Hazards to Humans and Domestic Animals") == "PRECAUTIONARY"
    assert detect_header("AGRICULTURAL USE REQUIREMENTS") == "AG_USE"
    assert detect_header("WARNING / AVISO") == "SIGNAL"
    assert detect_header("Warning: this sentence is not a header") is None


def test_route_of() -> None:
    assert route_of("If swallowed") == "SWALLOWED" and route_of("If on skin or") == "SKIN"
    assert route_of("If in eyes") == "EYES" and route_of("If inhaled") == "INHALED" and route_of("Other") is None


def test_split_bullet_cid_glyph_in_route_cell_and_midline_glyph_is_text() -> None:
    ln = line([w("If", 72, 100), w("swallowed", 85, 100), w("(cid:121)", 140, 100, "Wingdings"), w("Call", 155, 100), w("now", 180, 100)])
    left, item, had, _ = split_bullet(ln)
    assert (left, item, had) == ("If swallowed", "Call now", True)
    mid = line([w("Gloves", 72, 100), w("(cid:116)", 110, 100, "Symbol"), w("14", 125, 100), w("mils", 140, 100)])
    assert split_bullet(mid)[2] is False  # a glyph mid-line is ordinary text, not a bullet


def test_caps_heading() -> None:
    assert is_caps_heading("NOTE TO PHYSICIAN") and not is_caps_heading("DO NOT reuse them.")


def test_first_aid_route_travels_with_children_and_resets_after_header() -> None:
    lines = [
        line([w("FIRST", 72, 100), w("AID", 100, 100)]),
        line([w("If", 72, 115), w("swallowed", 85, 115), w("(cid:121)", 140, 115), w("Call", 155, 115), w("a", 180, 115), w("doctor", 190, 115), w("now.", 220, 115)]),
        line([w("(cid:121)", 140, 130), w("Do", 155, 130), w("not", 170, 130), w("drink.", 190, 130)]),
        line([w("NOTE", 72, 160), w("TO", 100, 160), w("PHYSICIAN", 115, 160)]),
        line([w("Contains", 72, 175), w("a", 120, 175), w("solvent.", 130, 175)]),
    ]
    p = parse_label("L", [page(3, lines)])
    by_text = {s.raw_text: s for s in p.statements}
    assert by_text["Call a doctor now."].route == "SWALLOWED"
    assert by_text["Do not drink."].route == "SWALLOWED"
    assert by_text["Contains a solvent."].route is None  # reset at the NOTE TO PHYSICIAN heading


def test_outdented_paragraph_after_route_bullets_does_not_inherit_the_route() -> None:
    """Regression (Parazone label): 'NOTE TO PHYSICIAN: ...' kept route=SKIN from the preceding first-aid bullets."""
    lines = [
        line([w("FIRST", 72, 100), w("AID", 100, 100)]),
        line([w("IF", 72, 115), w("ON", 85, 115), w("SKIN:", 100, 115), w(".", 160, 115), w("Take", 170, 115), w("off", 195, 115), w("clothing.", 215, 115)]),
        line([w(".", 160, 130), w("Rinse", 170, 130), w("skin", 200, 130), w("now.", 225, 130)]),
        line([w("Administer", 72, 150), w("charcoal", 130, 150), w("now.", 180, 150)]),
    ]
    p = parse_label("L", [page(2, lines)])
    by_text = {s.raw_text: s for s in p.statements}
    assert by_text["Rinse skin now."].route == "SKIN"
    assert by_text["Administer charcoal now."].route is None


def test_page_furniture_is_listed_not_silently_merged() -> None:
    lines = [line([w("FIRST", 72, 100), w("AID", 100, 100)]), line([w("Rinse", 72, 115), w("well.", 100, 115)]), line([w("Page", 72, 700), w("3", 100, 700)])]
    p = parse_label("L", [page(3, lines)])
    assert {"page": 3, "text": "Page 3"} in p.furniture
    assert all("Page 3" not in s.raw_text for s in p.statements)


def test_letter_pages_are_excluded_and_recorded() -> None:
    letter = page(1, [line([w("Subject:", 72, 80)], 1), line([w("EPA", 72, 95), w("Registration", 90, 95), w("Number:", 140, 95)], 1), line([w("Dear", 72, 110), w("Sir", 100, 110)], 1)])
    p = parse_label("L", [letter])
    assert p.page_classes[1] == "LETTER" and p.statements == []


def test_ag_use_statements_are_kept_with_out_of_scope_section() -> None:
    lines = [line([w("AGRICULTURAL", 72, 100), w("USE", 150, 100), w("REQUIREMENTS", 180, 100)]), line([w("Do", 72, 115), w("not", 90, 115), w("enter.", 110, 115)])]
    p = parse_label("L", [page(8, lines)])
    assert [s.section_id for s in p.statements] == ["AG_USE", "AG_USE"]
