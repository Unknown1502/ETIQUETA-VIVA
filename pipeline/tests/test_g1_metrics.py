"""Benchmark metric and decision-rule tests (task 0.10). Requirements: 1.2-1.6. Synthetic data with hand-computed values.

Spanish is never typed: 'ES' sides are opaque hashes supplied by the tests.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmark" / "g1"))
import metrics as M  # noqa: E402

ES = {"E1": "h1", "E2": "h2", "E3": "h3"}


def gold(i: int, text: str, entry: str | None, section: str = "FIRST_AID", page: int = 1) -> dict:
    return {"goldId": f"L:g{i}", "page": page, "section": section, "text": text, "goldGuideEntryId": entry, "annotator": "A"}


def st(i: int, text: str, page: int = 1) -> dict:
    return {"statement_id": f"s{i}", "page": page, "raw_text": text}


def res(ids: list[str], status: str, entry: str | None = None, es: str | None = None) -> dict:
    return {"statementIds": ids, "status": status, "entryRefs": [entry] if entry else [], "esSha256": es}


def test_coverage_counts_only_correct_matches_over_gold_denominator() -> None:
    g = [gold(1, "Call a doctor.", "E1"), gold(2, "Move person to air.", "E2"), gold(3, "Product specific line.", None), gold(4, "Another one.", None)]
    s = [st(1, "Call a doctor."), st(2, "Move person to air."), st(3, "Product specific line.")]
    r = [res(["s1"], "MATCHED_EXACT", "E1", "h1"), res(["s2"], "MATCHED_EXACT", "E2", "h2"), res(["s3"], "UNMATCHED_NO_ENTRY")]
    m = M.label_metrics(g, s, r, ES)
    assert (m["goldEligible"], m["matchedCorrect"], m["ceilingCount"]) == (4, 2, 2)


def test_denominator_includes_gold_statements_the_parser_failed_to_extract() -> None:
    g = [gold(1, "Call a doctor.", "E1"), gold(2, "Statement the parser never produced.", "E2")]
    s = [st(1, "Call a doctor.")]
    r = [res(["s1"], "MATCHED_EXACT", "E1", "h1")]
    m = M.label_metrics(g, s, r, ES)
    assert m["goldEligible"] == 2 and m["matchedCorrect"] == 1 and m["extractionRecovered"] == 1
    assert M.aggregate({"L": m}, {"L": {}}, {}, {"L": [("s1",)]}, {"L"}, {"L"}, True)["metrics"]["coverage"] == 0.5


def test_wrong_entry_or_wrong_spanish_hash_does_not_count_as_covered() -> None:
    g = [gold(1, "Call a doctor.", "E1")]
    s = [st(1, "Call a doctor.")]
    wrong_entry = M.label_metrics(g, s, [res(["s1"], "MATCHED_EXACT", "E2", "h2")], ES)
    wrong_hash = M.label_metrics(g, s, [res(["s1"], "MATCHED_EXACT", "E1", "other")], ES)
    assert wrong_entry["matchedCorrect"] == 0 and wrong_hash["matchedCorrect"] == 0


def test_accepted_match_with_no_gold_counterpart_counts_against_precision() -> None:
    g = [gold(1, "Call a doctor.", "E1")]
    s = [st(1, "Call a doctor."), st(2, "Extra statement.")]
    r = [res(["s1"], "MATCHED_EXACT", "E1", "h1"), res(["s2"], "MATCHED_EXACT", "E3", "h3")]
    m = M.label_metrics(g, s, r, ES)
    assert (m["accepted"], m["acceptedCorrect"]) == (2, 1)


def test_alignment_uses_normalized_text_and_page_and_each_statement_once() -> None:
    g = [gold(1, "Call a doctor.", "E1", page=2), gold(2, "Call a doctor.", "E1", page=2)]
    s = [st(1, "  call a DOCTOR ", page=2)]
    m = M.label_metrics(g, s, [res(["s1"], "MATCHED_EXACT", "E1", "h1")], ES)
    assert m["extractionRecovered"] == 1 and m["matchedCorrect"] == 1  # one extracted statement cannot satisfy two gold rows
    assert M.label_metrics([gold(1, "x y z.", "E1", page=3)], [st(1, "x y z.", page=2)], [], ES)["extractionRecovered"] == 0


# --------------------------------------------------------------------------- decision rule (docs/16 §8)
@pytest.mark.parametrize(
    ("cov", "crit", "neg", "tpl", "audit", "gold", "review", "expected"),
    [
        (0.70, 0, 0, 0, True, True, True, "PASS"),
        (0.60, 0, 0, 0, True, True, True, "PASS"),
        (0.599, 0, 0, 0, True, True, True, "NO_GO"),
        (0.95, 1, 0, 0, True, True, True, "NO_GO"),
        (0.95, 0, 1, 0, True, True, True, "NO_GO"),
        (0.95, 0, 0, 1, True, True, True, "NO_GO"),
        (0.95, 1, 0, 0, False, False, False, "NO_GO"),  # safety outranks incompleteness
        (0.95, 0, 0, 0, False, True, True, "INCOMPLETE"),
        (0.95, 0, 0, 0, True, False, True, "INCOMPLETE"),
        (0.95, 0, 0, 0, True, True, False, "INCOMPLETE"),
        (0.10, 0, 0, 0, False, True, True, "INCOMPLETE"),  # incomplete is never a coverage NO_GO
        (None, 0, 0, 0, True, False, False, "INCOMPLETE"),
    ],
)
def test_decision_rule(cov, crit, neg, tpl, audit, gold, review, expected) -> None:
    assert M.decide(cov, crit, neg, tpl, audit, gold, review)[0] == expected


def aggregate_with(audit: dict, accepted: dict, per_label: dict, gold_present: set, review: bool = True) -> dict:
    return M.aggregate(per_label, {"L": {"signalWordOnLabel": "DANGER"}}, audit, accepted, gold_present, {"L"}, review)


def test_unaudited_accepted_match_makes_the_run_incomplete_never_pass() -> None:
    pl = {"L": {"goldEligible": 10, "matchedCorrect": 9, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 9, "acceptedCorrect": 9}}
    out = aggregate_with({}, {"L": [(f"s{i}",) for i in range(9)]}, pl, {"L"})
    assert out["decision"] == "INCOMPLETE" and out["auditComplete"] is False


def test_fully_audited_run_above_threshold_passes_only_when_everything_is_complete() -> None:
    pl = {"L": {"goldEligible": 10, "matchedCorrect": 7, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 7, "acceptedCorrect": 7}}
    audit = {("L", f"s{i}"): {"verdict": "CORRECT"} for i in range(7)}
    out = aggregate_with(audit, {"L": [(f"s{i}",) for i in range(7)]}, pl, {"L"})
    assert out["decision"] == "PASS" and out["metrics"]["coverage"] == 0.7


@pytest.mark.negation
def test_a_single_audited_negation_error_forces_no_go_even_at_high_coverage() -> None:
    pl = {"L": {"goldEligible": 10, "matchedCorrect": 10, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 10, "acceptedCorrect": 10}}
    audit = {("L", f"s{i}"): {"verdict": "CORRECT"} for i in range(10)}
    audit[("L", "s3")] = {"verdict": "CRITICAL_ERROR(negation)", "reason": "negation"}
    out = aggregate_with(audit, {"L": [(f"s{i}",) for i in range(10)]}, pl, {"L"})
    assert out["decision"] == "NO_GO" and out["metrics"]["negationErrors"] == 1 and out["metrics"]["criticalErrors"] == 1


def test_invalid_template_substitution_forces_no_go() -> None:
    pl = {"L": {"goldEligible": 10, "matchedCorrect": 10, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 10, "acceptedCorrect": 10}}
    audit = {("L", f"s{i}"): {"verdict": "CORRECT"} for i in range(10)}
    audit[("L", "s1")] = {"verdict": "CRITICAL_ERROR(template slot)", "reason": "template slot"}
    out = aggregate_with(audit, {"L": [(f"s{i}",) for i in range(10)]}, pl, {"L"})
    assert out["decision"] == "NO_GO" and out["metrics"]["templateErrors"] == 1


def test_not_computable_block_contains_no_coverage_derived_number_not_even_zero() -> None:
    nc = M.not_computable(accepted=0, reasons=["gold missing"])
    assert nc["decision"] == "INCOMPLETE" and nc["decisionReasons"][-1] == "gold missing"
    for k in ("extractionRecall", "coverage", "macroCoverage", "attainableCeiling", "precision", "dangerWarningCoverage"):
        assert nc["metrics"][k] is None, k


def test_macro_coverage_is_the_mean_of_per_label_coverage_and_differs_from_micro() -> None:
    pl = {
        "A": {"goldEligible": 100, "matchedCorrect": 90, "ceilingCount": 100, "extractionRecovered": 100, "accepted": 90, "acceptedCorrect": 90},
        "B": {"goldEligible": 10, "matchedCorrect": 0, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 0, "acceptedCorrect": 0},
    }
    audit = {("A", f"s{i}"): {"verdict": "CORRECT"} for i in range(90)}
    out = M.aggregate(pl, {"A": {}, "B": {}}, audit, {"A": [(f"s{i}",) for i in range(90)]}, {"A", "B"}, {"A", "B"}, True)
    assert out["metrics"]["coverage"] == pytest.approx(90 / 110) and out["metrics"]["macroCoverage"] == pytest.approx(0.45)


def test_number_unit_error_is_critical_and_counted_separately() -> None:
    pl = {"L": {"goldEligible": 10, "matchedCorrect": 10, "ceilingCount": 10, "extractionRecovered": 10, "accepted": 10, "acceptedCorrect": 10}}
    audit = {("L", f"s{i}"): {"verdict": "CORRECT"} for i in range(10)}
    audit[("L", "s2")] = {"verdict": "CRITICAL_ERROR(number/unit)", "reason": "number/unit"}
    out = aggregate_with(audit, {"L": [(f"s{i}",) for i in range(10)]}, pl, {"L"})
    assert out["decision"] == "NO_GO" and out["metrics"]["numberUnitErrors"] == 1 and out["metrics"]["criticalErrors"] == 1


def test_no_gold_means_incomplete_and_coverage_is_not_computed() -> None:
    out = M.aggregate({}, {"L": {}}, {}, {}, set(), {"L"}, False)
    assert out["decision"] == "INCOMPLETE" and out["metrics"]["coverage"] is None


def test_bootstrap_is_reproducible_and_bounded() -> None:
    data = [(5, 10), (8, 10), (2, 10), (9, 10)]
    a, b = M.bootstrap_ci(data, 500), M.bootstrap_ci(data, 500)
    assert a == b and 0.0 <= a[0] <= a[1] <= 1.0 and M.bootstrap_ci([], 10) is None
