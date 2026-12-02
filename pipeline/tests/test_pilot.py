"""Pilot module tests: selection rule, segmentation-independent coverage, categories, human-metric computation, honesty of exports.
English-only placeholder text; no Spanish is typed."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
sys.path.insert(0, str(G1))
import pilot as P  # noqa: E402
import pilot_verdict as V  # noqa: E402


def ent(eid: str, en: str, ok: bool = True) -> dict:
    return {"entryId": eid, "en": en, "es": f"es-{eid}", "pairing": "POSITIONAL_OK" if ok else "FLAGGED", "isTemplate": False}


GUIDE = P.GuideTokens([ent("E1", "Call a doctor immediately."), ent("E2", "Rinse the skin with plenty of water."), ent("E3", "Wear gloves while mixing.", ok=False),
                       ent("E4", "Do not induce vomiting unless told to do so by a doctor.")])


# --------------------------------------------------------------------------- selection rule
def manifest() -> list[dict]:
    return json.loads((G1 / "corpus" / "manifest.json").read_text(encoding="utf-8"))["labels"]


def test_selection_is_deterministic_and_independent_of_input_order() -> None:
    a, b = P.select_pilot(manifest()), P.select_pilot(list(reversed(manifest())))
    assert a == b and a["labels"][:2] == list(P.PILOT_FIXED) and a["third"] not in P.PILOT_FIXED


def test_selection_rule_filters_are_applied_and_documented() -> None:
    s = P.select_pilot(manifest())
    by = {l["labelFileId"]: l for l in manifest()}
    third = by[s["third"]]
    fixed = [by[i] for i in P.PILOT_FIXED]
    assert third["registrySignalWord"] not in {f["registrySignalWord"] for f in fixed}
    assert third["registrant"] not in {f["registrant"] for f in fixed} and third["pages"] <= P.MAX_PAGES
    assert s["third"] in s["candidatesAfterFilters"] and s["tieBreakOrder"][0] == s["third"]
    excluded = {r["labelFileId"] for r in s["table"] if r["excludedBecause"]}
    assert excluded.isdisjoint(s["candidatesAfterFilters"]) and len(s["table"]) == 18


def test_selection_uses_no_parser_output() -> None:
    src = (G1 / "pilot.py").read_text(encoding="utf-8")
    body = src[src.index("def select_pilot"): src.index("# --------------------------------------------------------------------------- tokens")]
    for banned in ("process_label", "extract_pages", "parse_label", "hypothetical", "signalWordOnLabel", "firstAidTable", "statements"):
        assert banned not in body, banned


def test_independent_label_is_the_pilot_label_with_fewest_pages() -> None:
    s = P.select_pilot(manifest())
    assert s["independentLabel"] == min(s["labels"], key=lambda i: (s["pages"][i], i))


# --------------------------------------------------------------------------- tokens and categories
def test_tokens_ignore_case_punctuation_bullets_and_glyphs() -> None:
    assert P.toks("(cid:121) Call a DOCTOR, immediately!") == ("call", "a", "doctor", "immediately")
    assert P.toks("15-20 minutes. 2.5 oz") == ("15-20", "minutes", "2.5", "oz")


def test_stream_coverage_is_independent_of_statement_boundaries() -> None:
    parts = [P.toks("Call a"), P.toks("doctor immediately.")]  # one guide phrase split across two statements
    assert P.stream_coverage(parts, GUIDE) == [1.0, 1.0]
    assert P.stream_coverage([P.toks("Call a doctor immediately. Then dance wildly.")], GUIDE) == [pytest.approx(4 / 7)]
    assert P.stream_coverage([P.toks("Dance wildly.")], GUIDE) == [0.0]


def test_stream_coverage_ignores_flagged_pairs_and_one_or_two_word_phrases() -> None:
    assert P.stream_coverage([P.toks("Wear gloves while mixing.")], GUIDE) == [0.0]  # E3 is flagged: not usable
    tiny = P.GuideTokens([ent("T", "water")])
    assert P.stream_coverage([P.toks("Add water here.")], tiny) == [0.0]


def test_categories() -> None:
    def cat(text: str, frac: float = 0.0) -> str:
        return P.categorize(text, GUIDE, frac)["category"]

    assert cat("Call a doctor immediately.") == "EXACT"
    assert cat("Wear gloves while mixing.") == "EXACT_UNUSABLE_PAIR"
    assert cat("Call a doctor.", 1.0) == "STREAM_COVERED"
    assert cat("Call a doctor immediately. Then dance.", 0.6) == "PARTIAL"
    assert cat("Rinse the skin with plenty of cold water.") == "NEAR_VARIANT"
    assert cat("Completely unrelated product specific advice here.") == "NO_COUNTERPART"


def test_near_variant_is_never_counted_toward_the_allowed_ceilings() -> None:
    rows = [{"category": c, "tokens": 5, "coveredFraction": 0.0, "usable": True, "engineHypothetical": False}
            for c in ("EXACT", "STREAM_COVERED", "EXACT_UNUSABLE_PAIR", "NEAR_VARIANT", "NO_COUNTERPART")]
    c = P.summarize(rows)["ceilings"]
    assert c["A_exactOnly"] == 0.2 and c["B_plusSegmentationFixable"] == 0.4 and c["B2_plusFlaggedPairsIfHumansResolveThem"] == 0.6
    assert c["C_plusNearVariants_NOT_ACHIEVABLE_WITHOUT_FUZZY"] == 0.8


# --------------------------------------------------------------------------- verdict rules
def fake_cov(all_b2: float, core_b2: float, single_core_b2: float = 0.99) -> dict:
    def blk(b2: float) -> dict:
        return {"statements": 100, "byCategory": {k: 0 for k in P.CATEGORIES} | {"NO_COUNTERPART": 50}, "exactButEngineRejects": 0,
                "ceilings": {"A_exactOnly": b2, "B_plusSegmentationFixable": b2, "B2_plusFlaggedPairsIfHumansResolveThem": b2}}
    return {"machineMeasurements": {"pooledAllCoveredSections": blk(all_b2), "pooledCoreSections": blk(core_b2),
                                    "perLabel": {"L": {"coreSections": blk(single_core_b2), "overall": blk(single_core_b2)}}}}


@pytest.mark.parametrize(("a", "c", "expected"), [(0.30, 0.45, "NOT_SUPPORTIVE"), (0.30, 0.55, "INCONCLUSIVE"), (0.30, 0.65, "SUPPORTIVE"), (0.62, 0.40, "SUPPORTIVE")])
def test_verdict_uses_pooled_ceilings_only(a: float, c: float, expected: str) -> None:
    # a single label at 99% must not rescue a weak pooled result (the flaw in the first draft of this rule)
    assert V.verdict(fake_cov(a, c))["indicator"] == expected


def test_sensitivity_bound_removes_only_statements_without_any_guide_counterpart() -> None:
    s = {"statements": 10, "byCategory": {k: 0 for k in P.CATEGORIES} | {"EXACT": 2, "STREAM_COVERED": 1, "EXACT_UNUSABLE_PAIR": 1, "NEAR_VARIANT": 2, "NO_COUNTERPART": 4}}
    assert V._sens(s) == pytest.approx(4 / 6)
    assert V._sens({"statements": 3, "byCategory": {k: 0 for k in P.CATEGORIES} | {"NO_COUNTERPART": 3}}) is None


def test_verdict_threshold_is_the_unchanged_g1_threshold() -> None:
    assert V.SUPPORTIVE == 0.60 == P.THRESHOLD


# --------------------------------------------------------------------------- human-dependent metrics
def gold_row(i: int, text: str, entry: str | None, section: str = "FIRST_AID", page: int = 1) -> dict:
    return {"goldId": f"L:g{i}", "page": page, "section": section, "text": text, "goldGuideEntryId": entry}


def test_human_metrics_are_computed_separately_and_the_denominator_includes_parser_misses() -> None:
    gold = {"L": [gold_row(1, "Call a doctor immediately.", "E1"), gold_row(2, "Rinse the skin with plenty of water.", "E2"),
                  gold_row(3, "Product specific advice.", None), gold_row(4, "A statement the parser never produced.", None)]}
    page_text = {"L": {1: "Call a doctor immediately. Rinse the skin with plenty of water. Product specific advice."}}
    stmts = {"L": [{"statement_id": "s1", "page": 1, "raw_text": "Call a doctor immediately."}, {"statement_id": "s2", "page": 1, "raw_text": "Rinse the skin with plenty of water."},
                   {"statement_id": "s3", "page": 1, "raw_text": "Product specific advice."}]}
    es = {"E1": "h1", "E2": "h2"}
    strict = {"L": [{"statementIds": ["s1"], "status": "MATCHED_EXACT", "entryRefs": ["E1"], "esSha256": "h1"}]}
    hyp = {"L": [{"statementIds": ["s1"], "status": "HYPOTHETICAL_EXACT", "entryRefs": ["E1"], "esSha256": None},
                 {"statementIds": ["s2"], "status": "HYPOTHETICAL_EXACT", "entryRefs": ["E2"], "esSha256": None}]}
    m = P.compute_human_metrics(gold, page_text, stmts, strict, hyp, es, {"E1", "E2"})
    assert m["goldEligibleStatements"] == 4
    assert m["A_pdfExtractionRecall"]["textPresentExact"] == 0.75
    assert m["B_statementSegmentationRecall"] == 0.75
    assert m["C_guidePhraseAvailability"]["englishExists"] == 0.5
    assert m["D_exactMatchingCoverage"]["strictVerifiedOnly"] == 0.25
    assert m["D_exactMatchingCoverage"]["hypotheticalIfPairingOkEntriesWereVerified"] == 0.5
    assert m["E_acceptedMatchPrecision"] == 1.0 and m["acceptedMatches"] == 1
    assert m["perSection"]["FIRST_AID"]["gold"] == 4 and m["perLabel"]["L"]["gold"] == 4


def test_human_metrics_detect_text_present_but_mis_spaced() -> None:
    gold = {"L": [gold_row(1, "Call a doctor immediately.", None)]}
    m = P.compute_human_metrics(gold, {"L": {1: "Calladoctorimmediately."}}, {"L": []}, {"L": []}, {"L": []}, {}, set())
    assert m["A_pdfExtractionRecall"] == {"textPresentExact": 0.0, "textPresentIgnoringSpaces": 1.0} and m["B_statementSegmentationRecall"] == 0.0
    assert m["E_acceptedMatchPrecision"] is None  # no accepted matches: precision is undefined, not 100%


@pytest.mark.skipif(not (G1.parents[1] / "reports" / "g1" / "pilot" / "PILOT-GUIDE-VERIFICATION.csv").exists(), reason="pilot sheet not generated")
def test_pilot_guide_sheet_is_importable_by_the_normal_verification_workflow(tmp_path: Path) -> None:
    """Simulates a human filling ONE row, in a temporary copy of the guide. The real entries.json is never touched."""
    from ev_pipeline.guide import review_csv as R

    import hashlib

    gdir = G1.parents[1] / "data" / "guide" / "STGPL-2e-2024-12"

    def real_hashes() -> dict[str, str]:
        return {n: hashlib.sha256((gdir / n).read_bytes()).hexdigest() for n in ("entries.json", "verification.json")}

    real_before = real_hashes()
    sheet = G1.parents[1] / "reports" / "g1" / "pilot" / "PILOT-GUIDE-VERIFICATION.csv"
    rows = list(csv.DictReader(sheet.open(encoding="utf-8-sig")))
    clean = next(r for r in rows if r["extraction_status"] == "POSITIONAL_OK" and r["template_candidate"] == "no")
    clean.update(reviewer_verdict="VERIFIED", reviewer_role="ES-reviewer", reviewed_on="2026-05-01")
    work = tmp_path / "guide"
    work.mkdir()
    (work / "entries.json").write_bytes((G1.parents[1] / "data" / "guide" / "STGPL-2e-2024-12" / "entries.json").read_bytes())
    filled = tmp_path / "filled.csv"
    with filled.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    res = R.import_sheets([filled], work / "entries.json")
    assert res["errors"] == [] and res["applied"] == {"VERIFIED": 1, "REJECTED": 0}
    ents = {e["entryId"]: e for e in json.loads((work / "entries.json").read_text(encoding="utf-8"))["entries"]}
    assert ents[clean["entry_id"]]["verification"]["status"] == "VERIFIED"
    assert real_before == real_hashes()  # the real entries.json and verification.json were not touched by the simulated import


# --------------------------------------------------------------------------- exports and honesty (real repository state)
OUT = G1.parents[1] / "reports" / "g1" / "pilot"


@pytest.mark.skipif(not (OUT / "PILOT-COVERAGE.json").exists(), reason="pilot report not generated")
def test_generated_pilot_artifacts_do_not_pretend_human_work_exists() -> None:
    cov = json.loads((OUT / "PILOT-COVERAGE.json").read_text(encoding="utf-8"))
    assert cov["isG1Benchmark"] is False and cov["g1Unchanged"]["minCoverage"] == 0.6 and cov["g1Unchanged"]["labels"] == 20
    hd = cov["humanDependent"]
    if hd["status"] == "PENDING":
        assert hd["metrics"] is None and hd["independentReviewAgreement"] is None and cov["exports"]["goldRowsExported"] == 0
        rows = list(csv.DictReader((OUT / "PILOT-GOLD-ANNOTATIONS.csv").open(encoding="utf-8-sig")))
        assert rows == []
    sheet = list(csv.DictReader((OUT / "PILOT-GUIDE-VERIFICATION.csv").open(encoding="utf-8-sig")))
    assert sheet and all(not r["reviewer_verdict"] and not r["reviewer_role"] and r["current_status"] == "NEEDS_MANUAL" for r in sheet)
    assert (OUT / "PILOT-DECISION.md").read_text(encoding="utf-8").count("not a G1 result") >= 1
