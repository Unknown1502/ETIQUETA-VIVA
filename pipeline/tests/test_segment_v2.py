"""G1-B segmentation rules (SEG_V2). SYNTHETIC pages only. Each rule is opt-in; SEG_V1 (the default) keeps the recorded G1 baseline.

Every v2 change keeps the source text: nothing is reworded, a split keeps both parts, a join concatenates verbatim, and an unreadable
page is recorded as one UNPARSED record instead of disappearing (docs/09 §5-8, docs/16 §3: parser misses must stay visible).
"""

from __future__ import annotations

import re

from ev_pipeline.match.engine import Stmt, match_all
from ev_pipeline.match.index import build_index
from ev_pipeline.pdf.extract import Line, PageData, Word
from ev_pipeline.segment.statements import SEG_V1, SEG_V2, UNREADABLE_SECTION, Statement, parse_label, split_sentences


def w(text: str, x0: float, top: float, font: str = "Arial", size: float = 9.0) -> Word:
    return Word(text, x0, x0 + 5 * len(text), top, top + 9, font, size)


def ln(text: str, top: float, x0: float = 72, page: int = 3, column: int = 0, font: str = "Arial") -> Line:
    words, x = [], x0
    for t in text.split():
        words.append(w(t, x, top, font))
        x += 5 * len(t) + 4
    return Line(page, column, words)


def pg(n: int, lines: list[Line], n_chars: int = 999) -> PageData:
    return PageData(n, 612, 792, n_chars, 1, lines)


def texts(parsed) -> list[str]:  # noqa: ANN001
    return [s.raw_text for s in parsed.statements]


GLYPHS = " ".join(f"(cid:{n})(cid:{n + 1})" for n in range(70, 110))


def test_v1_is_the_default_and_records_no_v2_metadata() -> None:
    p = parse_label("L", [pg(3, [ln("FIRST AID", 100), ln("If swallowed: Call a doctor.", 120)])])
    assert p.rules_version == "seg-v1" and p.text_layer == {} and p.printed_pages == {}
    assert texts(p) == ["FIRST AID", "If swallowed: Call a doctor."]


def test_an_unreadable_glyph_id_page_is_one_unparsed_record_and_closes_the_section() -> None:
    pages = [pg(3, [ln("STORAGE AND DISPOSAL", 100), ln("Store in a cool, dry place.", 120)]),
             pg(4, [ln(GLYPHS, 100), ln(GLYPHS, 120)]),
             pg(5, [ln("Apply at planting.", 100)])]
    v1 = parse_label("L", pages)
    assert sum(1 for s in v1.statements if s.section_id == "STORAGE") >= 3  # the defect: glyph ids counted as storage statements
    v2 = parse_label("L", pages, rules=SEG_V2)
    assert v2.text_layer[4]["kind"] == "GLYPH_IDS" and v2.text_layer[3]["kind"] == "TEXT"
    unparsed = [s for s in v2.statements if s.role == "UNPARSED"]
    assert len(unparsed) == 1 and unparsed[0].section_id == UNREADABLE_SECTION and unparsed[0].page == 4
    assert unparsed[0].raw_text == f"{GLYPHS} {GLYPHS}" and unparsed[0].ops == ["unreadable-page:GLYPH_IDS"]  # raw text kept
    assert [s.raw_text for s in v2.statements if s.section_id == "STORAGE"] == ["STORAGE AND DISPOSAL", "Store in a cool, dry place."]
    assert "Apply at planting." not in texts(v2)  # no section is open after an unreadable page: its headers could not be read


def test_a_page_with_too_few_characters_is_recorded_as_no_text() -> None:
    v2 = parse_label("L", [pg(3, [ln("FIRST AID", 100)]), pg(4, [ln("x y", 100)], n_chars=3)], rules=SEG_V2)
    assert v2.text_layer[4]["kind"] == "NO_TEXT"
    assert [(s.page, s.role, s.ops) for s in v2.statements if s.role == "UNPARSED"] == [(4, "UNPARSED", ["unreadable-page:NO_TEXT"])]


def test_a_page_number_in_the_margin_is_furniture_and_gives_the_printed_page() -> None:
    footer = ln("0728 AMV1091 Granular Insecticide Page 2 of 6", 772)
    body = ln("Wear gloves. See page 2", 300)
    pages = [pg(3, [ln("PERSONAL PROTECTIVE EQUIPMENT", 100), body, footer])]
    v1 = parse_label("L", pages)
    assert any("Page 2 of 6" in t for t in texts(v1))  # the defect: the footer is glued into a PPE statement
    v2 = parse_label("L", pages, rules=SEG_V2)
    assert not any("Page 2 of 6" in t for t in texts(v2)) and v2.printed_pages == {3: 2}
    assert {"page": 3, "text": footer.text, "rule": "margin-page-number"} in v2.furniture  # recorded, not silently dropped
    assert any(t.endswith("See page 2") for t in texts(v2))  # the same words in the body of the page are statement text


def test_conflicting_page_numbers_give_no_printed_page() -> None:
    pages = [pg(3, [ln("FIRST AID", 100), ln("Page 2", 772), ln("Page 7", 20)])]
    assert parse_label("L", pages, rules=SEG_V2).printed_pages == {}


def test_a_first_aid_route_prefix_is_split_into_the_route_header_and_the_instruction() -> None:
    pages = [pg(3, [ln("FIRST AID", 100), ln("If swallowed: Call a poison control center or doctor immediately for treatment advice.", 120),
                    ln("Do not induce vomiting unless told to do so by a poison control center or doctor.", 135)])]
    v1 = parse_label("L", pages)
    assert texts(v1)[1].startswith("If swallowed: Call")
    v2 = parse_label("L", pages, rules=SEG_V2)
    head, item, nxt = v2.statements[1], v2.statements[2], v2.statements[3]
    assert (head.raw_text, head.role, head.route) == ("If swallowed:", "HEADER", "SWALLOWED")
    assert (item.raw_text, item.role, item.route, item.list_header_id) == (
        "Call a poison control center or doctor immediately for treatment advice.", "STATEMENT", "SWALLOWED", head.statement_id)
    assert "route-prefix-split" in head.ops and "route-prefix-split" in item.ops
    assert nxt.route == "SWALLOWED" and nxt.raw_text.startswith("Do not induce vomiting unless")  # negation kept, route kept
    assert " ".join(texts(v2)[1:3]) == texts(v1)[1].split(" Do not")[0]  # nothing reworded or dropped


def test_route_prefix_split_applies_only_to_the_colon_form_inside_first_aid() -> None:
    pages = [pg(3, [ln("PRECAUTIONARY STATEMENTS", 100), ln("If swallowed: harmful.", 120), ln("FIRST AID", 140), ln("If swallowed, call a doctor.", 160)])]
    assert texts(parse_label("L", pages, rules=SEG_V2)) == ["PRECAUTIONARY STATEMENTS", "If swallowed: harmful.", "FIRST AID", "If swallowed, call a doctor."]


def test_a_sentence_cut_at_a_column_boundary_is_rejoined_verbatim() -> None:
    pages = [pg(3, [ln("ENVIRONMENTAL HAZARDS", 100), ln("Do not apply directly to water, to areas", 120),
                    ln("where surface water is present.", 100, x0=330, column=1)])]
    assert texts(parse_label("L", pages))[1:] == ["Do not apply directly to water, to areas", "where surface water is present."]
    v2 = parse_label("L", pages, rules=SEG_V2)
    (joined,) = v2.statements[1:]
    assert joined.raw_text == "Do not apply directly to water, to areas where surface water is present."
    assert joined.confidence == "LOW" and "continuation-joined-across-boundary" in joined.ops
    assert [c for _, c, _ in joined.lines] == [0, 1]  # both source lines stay in the provenance


def test_no_join_when_the_next_part_has_its_own_marker_or_the_first_part_is_terminated() -> None:
    bullet = Line(3, 0, [w("\u2022", 72, 135), w("shoes", 80, 135), w("plus", 112, 135), w("socks", 136, 135)])
    pages = [pg(3, [ln("PERSONAL PROTECTIVE EQUIPMENT", 100), ln("Applicators must wear long-sleeved shirt and long pants", 120), bullet,
                    ln("Wash PPE after use.", 150), ln("then store it apart.", 165, x0=330, column=1)])]
    got = texts(parse_label("L", pages, rules=SEG_V2))
    assert "shoes plus socks" in got and "Wash PPE after use." in got and "then store it apart." in got


def test_a_joined_list_header_keeps_its_items_attached() -> None:
    pages = [pg(3, [ln("STORAGE AND DISPOSAL", 100), ln("If the container is damaged and leaking", 120),
                    ln("or material has been spilled follow these procedures:", 100, x0=330, column=1),
                    Line(3, 1, [w("\u2022", 330, 120), w("Dike", 340, 120), w("the", 365, 120), w("spill.", 385, 120)])])]
    v2 = parse_label("L", pages, rules=SEG_V2)
    header = next(s for s in v2.statements if s.raw_text.startswith("If the container"))
    item = next(s for s in v2.statements if s.raw_text == "Dike the spill.")
    assert header.role == "HEADER" and header.raw_text.endswith("follow these procedures:")
    assert item.list_header_id == header.statement_id
    assert len({s.statement_id for s in v2.statements}) == len(v2.statements)


def test_statements_that_keep_raw_glyph_ids_are_flagged_low_confidence_with_text_unchanged() -> None:
    text = "Chemical-resistant gloves made of barrier laminate or Viton (cid:116) 14 mils."
    pages = [pg(3, [ln("PERSONAL PROTECTIVE EQUIPMENT", 100), ln(text, 120), ln("Wear goggles.", 140), ln("Store dry.", 160)])]
    s = next(s for s in parse_label("L", pages, rules=SEG_V2).statements if "Viton" in s.raw_text)
    assert s.raw_text == text and s.confidence == "LOW" and "glyph-ids-in-text" in s.ops


def _tokens(t: str) -> list[str]:
    return re.findall(r"[A-Za-z]+|\d+", t.casefold())


def test_v2_keeps_every_negation_and_number_of_the_source_lines() -> None:
    """No v2 rule drops, adds or reorders a word of section text (furniture aside), so negations and numbers survive (SAFE-006/007)."""
    lines = [ln("FIRST AID", 100), ln("If in eyes: Hold eye open and rinse slowly and gently with water for 15-20 minutes.", 120),
             ln("Do not give anything by mouth to an unconscious person.", 135), ln("Call 1-800-222-1222 or a doctor, not", 150),
             ln("later than 30 minutes after exposure.", 150, x0=330, column=1)]
    v2 = parse_label("L", [pg(3, lines)], rules=SEG_V2)
    assert _tokens(" ".join(texts(v2))) == _tokens(" ".join(l.text for l in lines))
    assert [s.route for s in v2.statements[2:4]] == ["EYES", "EYES"]


def test_route_split_items_match_route_items_in_the_guide_and_the_route_guard_holds() -> None:
    entries = [{"entryId": "SYN-1", "section": "6.5.3", "page": 1, "en": "Call a poison control center or doctor immediately for treatment advice.",
                "es": "[SYNTHETIC-ES-1]", "esSha256": "1" * 64, "verification": {"status": "VERIFIED"}, "pairing": "POSITIONAL_OK"}]
    pages = [pg(3, [ln("FIRST AID", 100), ln("If swallowed: Call a poison control center or doctor immediately for treatment advice.", 120)])]
    for rules, expected in ((SEG_V1, []), (SEG_V2, ["MATCHED_EXACT"])):
        sts: list[Statement] = parse_label("L", pages, rules=rules).statements
        views = [Stmt(s.statement_id, s.page, s.bbox, s.section_id, s.section_instance, s.block_id, s.role, s.raw_text, s.route, s.list_header_id) for s in sts]
        res = match_all(views, build_index(entries, sentence_split=split_sentences), "L", "0" * 64, "test", split_sentences)
        assert [r.status for r in res if r.status.startswith("MATCHED")] == expected
