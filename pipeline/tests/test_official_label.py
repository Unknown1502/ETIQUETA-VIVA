"""Official bilingual label pathway (SAFE-001, SAFE-004): pairing proposals, identity checks, human confirmation.

Pairing logic is tested on hand-built items (SYNTHETIC English/Spanish fragments). A separate test runs against the real
recorded bilingual label when the frozen corpus is present.
"""
# ruff: noqa: E501

from __future__ import annotations

from pathlib import Path

import pytest

from ev_pipeline.extract.label import ExtractedItem, LabelExtraction
from ev_pipeline.extract.lang import detect_language
from ev_pipeline.segment.statements import Parsed
from ev_pipeline.translate.official_label import OfficialDocument, confirm, find_pairs, records_from_pairs
from ev_pipeline.translate.workflow import Actor, WorkflowError

SHA = "f" * 64
LABEL = "087290-00035-20220824"
APPROVER = Actor("u-appr", frozenset({"approver"}))
TRANSLATOR = Actor("u-trans", frozenset({"translator"}))
DOC = OfficialDocument("1-1", LABEL, "2025-07-29", "https://example.invalid/official.pdf", SHA, 1234, "EXTRACTED", "synthetic-test")
BB = (50.0, 100.0, 250.0, 112.0)


def item(n: int, text: str, lang: str, blk: int, page: int = 1, sec: str = "FIRST_AID", inst: int = 1) -> ExtractedItem:
    return ExtractedItem(f"{LABEL}:p{page}:s{n}", "STATEMENT", page, sec, "STATEMENT", text, "EXTRACTED", [], [(page, 0 if lang == "en" else 1, BB)],
                         None, blk, inst, lang=lang)


def extraction(items: list[ExtractedItem]) -> LabelExtraction:
    return LabelExtraction(LABEL, SHA, 2, [], items, Parsed(LABEL, {}, [], [], None, 2), None)


# SYNTHETIC pairs: neutral wording, with numbers/units so the quantity checks are exercised.
EN1, ES1 = "Keep the blue box closed for 12 hours.", "SYNTHETIC Mantenga la caja azul cerrada durante 12 horas."  # ev-allow-spanish: synthetic
EN2, ES2 = "Do not open the red box.", "SYNTHETIC No abra la caja roja."  # ev-allow-spanish: synthetic


# ------------------------------------------------------------------ language detection (check only)
@pytest.mark.parametrize(("text", "lang"), [
    ("Wear long-sleeved shirt and long pants and shoes plus socks.", "en"),
    ("Do not enter or allow others to enter the treated area until sprays have dried.", "en"),
    ("Mantenga la caja azul cerrada durante las horas que se indican en el producto.", "es"),  # ev-allow-spanish: detection input
    ("NO mezcle en tanque este producto con ning\u00fan otro producto para el control de plagas", "es"),  # ev-allow-spanish: detection input
    ("DANGER", "unknown"),
    ("FIRST AID", "unknown"),
    ("[Willowood Paraquat 3 SL]", "unknown"),
    ("", "unknown"),
])
def test_language_detection(text: str, lang: str) -> None:
    assert detect_language(text) == lang


def test_spanish_on_the_label_is_never_matchable_english_source() -> None:
    assert not item(1, ES1, "es", 1).matchable and item(1, EN1, "en", 1).matchable


# ------------------------------------------------------------------ pairing
def test_adjacent_english_and_spanish_blocks_become_one_pair() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2)])
    (p,) = find_pairs(ex)
    assert p.alignment == "ADJACENT_BLOCK" and p.en_text == EN1 and p.es_text == ES1 and p.label_sha256 == SHA
    assert p.problems == [] and p.es_page == 1 and p.offerable


def test_two_sentences_in_one_block_each_side_pair_as_one_unit() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, EN2, "en", 1), item(3, ES1, "es", 2), item(4, ES2, "es", 2)])
    (p,) = find_pairs(ex)
    assert p.alignment == "ADJACENT_BLOCK" and p.en_text == f"{EN1} {EN2}" and p.es_text == f"{ES1} {ES2}" and len(p.en_ids) == 2


def test_equal_block_counts_pair_by_position_and_are_marked_lower_confidence() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, EN2, "en", 2), item(3, ES1, "es", 3), item(4, ES2, "es", 4)])
    pairs = find_pairs(ex)
    assert [p.alignment for p in pairs] == ["POSITIONAL", "POSITIONAL"]
    assert [(p.en_text, p.es_text) for p in pairs] == [(EN1, ES1), (EN2, ES2)]


def test_unequal_block_counts_are_unaligned_and_offered_to_nobody() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, EN2, "en", 2), item(3, ES1, "es", 3)])
    (p,) = find_pairs(ex)
    assert p.alignment == "UNALIGNED" and not p.offerable
    (rec,) = records_from_pairs(ex, [p])
    assert rec.status == "UNAVAILABLE" and rec.candidate is None and "could not be aligned" in rec.reasons[0]
    with pytest.raises(WorkflowError, match="UNALIGNED"):
        confirm(rec, p, APPROVER, "t", document=DOC, current_label_sha256=SHA)


def test_unknown_language_text_breaks_adjacency_so_nothing_is_paired_across_it() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, "DANGER PELIGRO", "unknown", 2), item(3, ES1, "es", 3)])
    assert find_pairs(ex) == []


def test_spanish_before_english_or_alone_pairs_with_nothing() -> None:
    assert find_pairs(extraction([item(1, ES1, "es", 1), item(2, EN1, "en", 2)])) == []
    assert find_pairs(extraction([item(1, ES1, "es", 1)])) == []
    assert find_pairs(extraction([])) == []


def test_a_pair_whose_numbers_differ_carries_a_hard_problem() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, "SYNTHETIC Mantenga la caja azul cerrada durante 24 horas.", "es", 2)])  # ev-allow-spanish: synthetic
    (p,) = find_pairs(ex)
    assert any(x.code == "QUANTITY_VALUE" and x.severity == "HARD" for x in p.problems)


# ------------------------------------------------------------------ records and confirmation
def pending(ex: LabelExtraction):
    pairs = find_pairs(ex)
    return pairs, records_from_pairs(ex, pairs)


def test_a_proposed_pair_is_pending_review_and_its_spanish_is_reviewer_only() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2)])
    _, (rec,) = pending(ex)
    assert rec.status == "PENDING_REVIEW" and rec.es_text is None and rec.candidate is not None
    assert rec.candidate["origin"] == "OFFICIAL_LABEL" and rec.candidate["es_text"] == ES1 and rec.candidate["esPage"] == 1
    assert ES1 not in str(rec.published())


def test_confirmation_by_an_approver_publishes_the_label_spanish_verbatim_with_provenance() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2)])
    (p,), (rec,) = pending(ex)
    out = confirm(rec, p, APPROVER, "2026-01-01", document=DOC, current_label_sha256=SHA)
    assert out.status == "VERIFIED_OFFICIAL_LABEL" and out.es_text == ES1 and out.es_text == p.es_text
    s = out.source
    assert s["labelSha256"] == SHA and s["labelFileId"] == LABEL and s["esPage"] == 1 and s["confirmedBy"] == "u-appr"
    assert s["associatedBy"].startswith("system:") and s["associatedBy"] != s["confirmedBy"]


@pytest.mark.parametrize("actor", [TRANSLATOR, Actor("x", frozenset())])
def test_only_an_approver_can_confirm_a_pairing(actor: Actor) -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2)])
    (p,), (rec,) = pending(ex)
    with pytest.raises(WorkflowError, match="only an approver"):
        confirm(rec, p, actor, "t", document=DOC, current_label_sha256=SHA)


def test_a_pair_from_a_different_label_file_is_stale_and_refused() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2)])
    (p,), (rec,) = pending(ex)
    with pytest.raises(WorkflowError, match="STALE_VERSION"):
        confirm(rec, p, APPROVER, "t", document=DOC, current_label_sha256="0" * 64)


def test_a_pair_cannot_be_confirmed_onto_a_different_statement() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, ES1, "es", 2), item(3, EN2, "en", 5)])
    (p,), (rec,) = pending(ex)
    other = ex.items[2]
    wrong = type(rec)(other.item_id, "FIRST_AID", None, EN2, "PENDING_REVIEW", rec.provenance, candidate={"origin": "x"})
    with pytest.raises(WorkflowError, match="does not belong"):
        confirm(wrong, p, APPROVER, "t", document=DOC, current_label_sha256=SHA)


def test_a_hard_problem_blocks_confirmation_even_for_an_approver() -> None:
    ex = extraction([item(1, EN1, "en", 1), item(2, "SYNTHETIC Mantenga la caja azul cerrada durante 24 horas.", "es", 2)])  # ev-allow-spanish: synthetic
    (p,), (rec,) = pending(ex)
    with pytest.raises(WorkflowError, match="hard check failed"):
        confirm(rec, p, APPROVER, "t", document=DOC, current_label_sha256=SHA, ack_warnings=True, note="looked fine")


def test_a_lost_negation_needs_an_acknowledgement_note() -> None:
    ex = extraction([item(1, EN2, "en", 1), item(2, "SYNTHETIC Abra la caja roja.", "es", 2)])  # ev-allow-spanish: synthetic
    (p,), (rec,) = pending(ex)
    with pytest.raises(WorkflowError, match="acknowledgement"):
        confirm(rec, p, APPROVER, "t", document=DOC, current_label_sha256=SHA)
    out = confirm(rec, p, APPROVER, "t", document=DOC, current_label_sha256=SHA, ack_warnings=True, note="Verified against the printed label.")
    assert out.source["acknowledged"] == ["NEGATION_LOST"]


# ------------------------------------------------------------------ real recorded bilingual label
CORPUS = Path(__file__).resolve().parents[2] / "benchmark" / "g1" / "corpus" / "pdfs" / "087290-00035-20220824.pdf"


@pytest.mark.skipif(not CORPUS.exists(), reason="frozen corpus PDF not present")
def test_real_bilingual_label_yields_candidates_but_never_publishes_spanish() -> None:
    from ev_pipeline.extract.label import extract_label

    ex = extract_label(CORPUS.read_bytes(), CORPUS.stem)
    es_items = [i for i in ex.items if i.kind == "STATEMENT" and i.lang == "es"]
    assert es_items, "the label prints Spanish; the extraction must recognise it"
    assert not any(i.matchable for i in es_items), "Spanish printed on the label must never be matchable English source"
    pairs = find_pairs(ex)
    recs = records_from_pairs(ex, pairs)
    assert all(r.status in ("PENDING_REVIEW", "UNAVAILABLE") and r.es_text is None for r in recs)
    assert all(r.synthetic is False for r in recs)
