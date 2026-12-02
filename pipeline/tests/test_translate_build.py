"""End to end on SYNTHETIC PDFs: extraction -> guide / official / human pathways -> merge -> validated package (SAFE-001..007).

Every Spanish string here is a synthetic placeholder or short synthetic test input. Nothing is product content.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
from typing import Any

import pytest
from pdfgen import make_pdf, make_two_column_pdf

from ev_pipeline.extract.label import LabelExtraction, extract_label
from ev_pipeline.guide.ingest import hash_side
from ev_pipeline.translate.build import build_label_package, build_records
from ev_pipeline.translate.official_label import OfficialDocument, confirm, find_pairs, records_from_pairs
from ev_pipeline.translate.package import validate_package
from ev_pipeline.translate.records import text_sha
from ev_pipeline.translate.workflow import Actor, approve, submit
from ev_pipeline.util import sha256_text

PAGE = ["PRECAUTIONARY STATEMENTS", "Wear gloves while mixing.", "Do not enter the treated area for 12 hours.", "Keep the lid closed."]
TRANS = Actor("u-trans", frozenset({"translator"}))
APPR = Actor("u-appr", frozenset({"approver"}))
NOW = "2026-01-01T00:00:00+00:00"
ES_GLOVES, ES_LID = "[SYNTHETIC-ES-GLOVES]", "[SYNTHETIC-ES-LID]"


def entry(eid: str, en: str, es: str, verified: bool) -> dict[str, Any]:
    return {"entryId": eid, "section": "PRECAUTIONARY", "page": 1, "en": en, "es": es, "enSha256": hash_side(en), "esSha256": hash_side(es),
            "pairing": "POSITIONAL_OK", "pairingFlags": [], "isTemplate": False,
            "verification": {"status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-01-01"} if verified else {"status": "NEEDS_MANUAL"}}


GUIDE = [entry("G1", "Wear gloves while mixing.", ES_GLOVES, True), entry("G2", "Keep the lid closed.", ES_LID, False)]


def ex_one() -> LabelExtraction:
    return extract_label(make_pdf([PAGE]), "SYN-B")


def item_id(ex: LabelExtraction, text: str) -> str:
    return next(i.item_id for i in ex.items if i.text == text)


def package(ex: LabelExtraction, entries=GUIDE, **kw: Any) -> dict[str, Any]:
    return build_label_package(ex, entries, product={"productId": "1-1", "name": "SYNTHETIC"}, url="https://example.invalid/x.pdf", accepted_date="2026-01-01",
                               versions=[ex.label_file_id], document_path=f"labels/{ex.label_file_id}.pdf", document_bytes=1234,
                               built_at=NOW, guide={"edition": "STGPL-2e-2024-12"},
                               capability_gates={"guideMatching": {"decision": "PASS", "resultSha256": "synthetic-test", "runId": "synthetic"}},
                               synthetic=True, **kw)


def by_text(pkg: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {s["en"]: s for s in pkg["statements"]}


# ------------------------------------------------------------------ guide pathway
def test_verified_guide_entry_publishes_unverified_entry_does_not_and_unknown_is_unavailable() -> None:
    ex = ex_one()
    pkg = package(ex)
    s = by_text(pkg)
    assert s["Wear gloves while mixing."]["status"] == "VERIFIED_GUIDE_EXACT" and s["Wear gloves while mixing."]["es"] == ES_GLOVES
    assert s["Keep the lid closed."]["status"] == "PENDING_REVIEW" and s["Keep the lid closed."]["es"] is None
    assert s["Do not enter the treated area for 12 hours."]["status"] == "UNAVAILABLE"
    assert ES_LID not in json.dumps(pkg), "an unverified guide entry's Spanish must never reach the package"
    assert validate_package(pkg, GUIDE) == []


def test_coverage_is_reported_per_source_for_the_built_package() -> None:
    cov = package(ex_one())["coverage"]
    assert (cov["guideExact"]["count"], cov["awaitingReview"]["count"], cov["untranslated"]["count"]) == (1, 1, 2)
    assert cov["officialLabelTranslation"]["count"] == 0 and cov["humanReviewed"]["count"] == 0
    assert "overall" not in cov


def test_every_english_statement_has_exactly_one_record() -> None:
    ex = ex_one()
    recs = build_records(ex, GUIDE)
    want = [i.item_id for i in ex.items if i.kind == "STATEMENT" and i.role in ("STATEMENT", "HEADER")]
    got = [i for r in recs for i in r.ids]
    assert sorted(got) == sorted(want) and len(set(got)) == len(got)


def test_a_guide_match_on_doubtful_text_is_demoted_to_unavailable() -> None:
    ex = ex_one()
    next(i for i in ex.items if i.text == "Wear gloves while mixing.").cls = "AMBIGUOUS_LAYOUT"
    s = by_text(package(ex))["Wear gloves while mixing."]
    assert s["status"] == "UNAVAILABLE" and s["es"] is None


def test_with_no_verified_entries_nothing_is_published() -> None:
    entries = [entry("G1", "Wear gloves while mixing.", ES_GLOVES, False)]
    pkg = package(ex_one(), entries)
    assert all(s["es"] is None for s in pkg["statements"]) and pkg["coverage"]["guideExact"]["count"] == 0
    assert ES_GLOVES not in json.dumps(pkg)


# ------------------------------------------------------------------ human pathway
def human_sub(ex: LabelExtraction, text: str, es: str, sha: str | None = None):
    sid = item_id(ex, text)
    from ev_pipeline.translate.records import Provenance

    s = submit("S1", TRANS, Provenance(ex.label_file_id, ex.sha256, sid, 1, (0, 0, 1, 1)), text, es, NOW,
               request_id="req-1", assigned_reviewer="u-appr", translator_qualification="tq-1", reviewer_qualification="rq-1")
    return approve(s, APPR, NOW, current_label_sha256=sha or ex.sha256, current_en_sha256=text_sha(text))


def test_a_human_approved_translation_is_published_and_the_package_validates() -> None:
    ex = ex_one()
    text = "Do not enter the treated area for 12 hours."
    pkg = package(ex, submissions=[human_sub(ex, text, "SYNTHETIC no entre 12 horas")])  # ev-allow-spanish: synthetic
    s = by_text(pkg)[text]
    assert s["status"] == "HUMAN_REVIEWED" and s["es"] == "SYNTHETIC no entre 12 horas"  # ev-allow-spanish: synthetic
    assert set(s["source"]) <= {"kind", "esSha256"} and s["source"]["kind"] == "HUMAN"  # DEC-036: no author, approver, qualification or review record
    assert "u-trans" not in json.dumps(pkg) and "u-appr" not in json.dumps(pkg)
    internal = next(r for r in build_records(ex, GUIDE, submissions=[human_sub(ex, text, "SYNTHETIC no entre 12 horas")]) if r.status == "HUMAN_REVIEWED")  # ev-allow-spanish: synthetic
    assert internal.source["author"] == "u-trans" and internal.source["approvers"] == ["u-appr"]  # the internal record keeps the full evidence
    assert pkg["coverage"]["humanReviewed"]["count"] == 1 and validate_package(pkg, GUIDE) == []


def test_a_human_translation_that_disagrees_with_a_verified_guide_entry_is_ambiguous_and_published_as_nothing() -> None:
    ex = ex_one()
    text = "Wear gloves while mixing."
    pkg = package(ex, submissions=[human_sub(ex, text, "[SYNTHETIC-ES-OTHER]")])
    s = by_text(pkg)[text]
    assert s["status"] == "AMBIGUOUS" and s["es"] is None
    assert "[SYNTHETIC-ES-OTHER]" not in json.dumps(pkg) and ES_GLOVES not in json.dumps(pkg)


def test_a_human_translation_that_agrees_with_the_guide_collapses_to_the_guide_source() -> None:
    ex = ex_one()
    text = "Wear gloves while mixing."
    s = by_text(package(ex, submissions=[human_sub(ex, text, ES_GLOVES)]))[text]
    assert s["status"] == "VERIFIED_GUIDE_EXACT" and s["es"] == ES_GLOVES


def test_an_approval_made_against_another_label_version_publishes_nothing() -> None:
    ex = ex_one()
    text = "Do not enter the treated area for 12 hours."
    old = human_sub(ex, text, "SYNTHETIC no entre 12 horas")  # ev-allow-spanish: synthetic
    old.label_sha256 = "0" * 64  # approved against an earlier label file
    pkg = package(ex, submissions=[old])
    s = by_text(pkg)[text]
    assert s["status"] == "STALE_VERSION" and s["es"] is None and pkg["coverage"]["staleVersion"]["count"] == 1


def test_a_submission_for_a_statement_that_no_longer_exists_is_ignored_not_attached_elsewhere() -> None:
    ex = ex_one()
    other = extract_label(make_pdf([["PRECAUTIONARY STATEMENTS", "Store away from food."]]), "SYN-B")
    sub = human_sub(other, "Store away from food.", "[SYNTHETIC-ES-STORE]")
    pkg = package(ex, submissions=[sub])
    assert all(s["status"] != "HUMAN_REVIEWED" for s in pkg["statements"]) and "[SYNTHETIC-ES-STORE]" not in json.dumps(pkg)


# ------------------------------------------------------------------ official pathway on a synthetic bilingual page
EN_COL = ["Keep the blue box closed and store it in the", "dark room for the whole day.", "Do not open the red box without the help of", "a trained person near the door."]
ES_COL = ["Mantenga la caja azul cerrada y guardela en la", "habitacion oscura durante todo el dia.", "No abra la caja roja sin la ayuda de", "una persona capacitada cerca de la puerta."]  # ev-allow-spanish: synthetic


def official_doc(ex: LabelExtraction) -> OfficialDocument:
    return OfficialDocument("1-1", ex.label_file_id, "2026-01-01", "https://example.invalid/official.pdf", ex.sha256, 1234, "EXTRACTED", "synthetic-test")


def bilingual() -> LabelExtraction:
    return extract_label(make_two_column_pdf("PRECAUTIONARY STATEMENTS", EN_COL, ES_COL), "SYN-BI")


def test_bilingual_columns_split_and_spanish_is_never_an_english_source_statement() -> None:
    ex = bilingual()
    langs = {i.lang for i in ex.items if i.kind == "STATEMENT" and i.role == "STATEMENT"}
    assert {"en", "es"} <= langs, langs
    pkg = package(ex, [])
    assert all("caja" not in s["en"] for s in pkg["statements"]), "Spanish printed on the label leaked into an English field"


def test_official_pairing_needs_a_confirmation_then_publishes_with_provenance() -> None:
    ex = bilingual()
    pairs = find_pairs(ex)
    assert pairs and all(p.label_sha256 == ex.sha256 for p in pairs)
    before = package(ex, [])
    assert before["coverage"]["officialLabelTranslation"]["count"] == 0 and before["coverage"]["awaitingReview"]["count"] >= 1
    assert "caja azul" not in json.dumps(before), "an unconfirmed pairing must not publish Spanish"
    (p, *_), (rec, *_) = pairs, records_from_pairs(ex, pairs)
    done = confirm(rec, p, APPR, NOW, document=official_doc(ex), current_label_sha256=ex.sha256)
    pkg = package(ex, [], confirmed_official=[done])
    s = next(x for x in pkg["statements"] if x["status"] == "VERIFIED_OFFICIAL_LABEL")
    assert s["es"] == p.es_text and s["source"]["labelSha256"] == ex.sha256 and s["source"]["esPage"] == 1
    assert validate_package(pkg, []) == []


def test_a_confirmation_made_for_an_earlier_label_file_is_stale_after_republication() -> None:
    ex = bilingual()
    pairs = find_pairs(ex)
    (p, *_), (rec, *_) = pairs, records_from_pairs(ex, pairs)
    done = confirm(rec, p, APPR, NOW, document=official_doc(ex), current_label_sha256=ex.sha256)
    done.source["labelSha256"] = "9" * 64
    done.provenance = type(done.provenance)("SYN-BI", "9" * 64, done.provenance.statement_id, 1, done.provenance.bbox)
    pkg = package(ex, [], confirmed_official=[done])
    assert pkg["coverage"]["officialLabelTranslation"]["count"] == 0 and pkg["coverage"]["staleVersion"]["count"] == 1
    assert p.es_text not in json.dumps(pkg)


# ------------------------------------------------------------------ the builder refuses to emit an invalid package
def test_builder_raises_when_a_verified_guide_entry_was_altered_after_extraction() -> None:
    ex = ex_one()
    bad = [entry("G1", "Wear gloves while mixing.", ES_GLOVES, True)]
    bad[0]["esSha256"] = sha256_text("the hash recorded when the entry was extracted")  # the stored Spanish no longer hashes to this
    with pytest.raises(ValueError, match="entry altered"):
        package(ex, bad)
