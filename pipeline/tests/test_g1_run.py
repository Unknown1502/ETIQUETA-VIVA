"""End-to-end honesty checks for the benchmark runner outputs. Requirements: 1.2-1.7.

These read the artifacts produced by `python benchmark/g1/run.py` and skip if it has not been run. They assert the *rules*,
not particular numbers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
RESULTS = G1 / "results" / "g1-results.json"
pytestmark = pytest.mark.skipif(not RESULTS.exists(), reason="benchmark has not been run")


def r() -> dict:
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_decision_is_never_pass_without_gold_audit_review_and_verified_guide() -> None:
    d = r()
    if d["decision"] == "PASS":
        assert d["annotationComplete"] and d["goldComplete"] and d["goldReviewComplete"] and d["auditComplete"]
        assert d["guideVerifiedEntries"] > 0 and d["metrics"]["coverage"] >= 0.60
        assert d["metrics"]["criticalErrors"] == d["metrics"]["negationErrors"] == d["metrics"]["templateErrors"] == 0


def test_incomplete_annotation_means_no_coverage_number_anywhere() -> None:
    d = r()
    if not d["annotationComplete"]:
        assert d["decision"] == "INCOMPLETE"
        assert d["goldSha256"] is None and d["labelsWithGold"] == 0
        assert all(d["metrics"][k] is None for k in ("coverage", "macroCoverage", "extractionRecall", "attainableCeiling", "precision", "dangerWarningCoverage"))
        assert d["perLabel"] == {} and d["perSection"] == {}
        final = json.loads((G1.parents[1] / "reports" / "g1" / "FINAL-G1-RESULTS.json").read_text(encoding="utf-8"))
        assert final["decision"] == "INCOMPLETE" and final["metrics"]["coverage"] is None
        text = (G1.parents[1] / "reports" / "g1" / "FINAL-G1-REPORT.md").read_text(encoding="utf-8")
        assert "NOT COMPUTABLE" in text and "not evidence of safety" in text


def test_results_record_provenance_and_are_reproducible_identifiers() -> None:
    d = r()
    for k in ("runId", "corpusManifestSha256", "corpusFreezeSha256", "engineVersion", "corpusVersion", "guideSourceSha256"):
        assert d[k]
    assert d["labelsInCorpus"] == 20
    manifest = (G1 / "corpus" / "manifest.json").read_bytes()
    import hashlib

    assert d["corpusManifestSha256"] == hashlib.sha256(manifest).hexdigest()


def test_strict_matching_accepts_nothing_while_no_guide_entry_is_verified() -> None:
    d = r()
    if d["guideVerifiedEntries"] == 0:
        assert d["metrics"]["acceptedMatches"] == 0
        for lid, v in d["preliminaryDiagnosticNotGate"].items():
            assert not any(k.startswith("MATCHED") for k in v["strict"]), lid


def test_no_spanish_appears_in_any_extraction_artifact_for_unmatched_or_hypothetical_results() -> None:
    for p in (G1 / "results").glob("extraction-*.json"):
        d = json.loads(p.read_text(encoding="utf-8"))
        assert "esText" not in json.dumps(d["statements"])  # statements carry source text only


def test_every_processed_label_is_in_the_report() -> None:
    d = r()
    assert not d["processingFailures"] or d["decision"] == "INCOMPLETE"
    report = (G1 / "results" / "g1-report.md").read_text(encoding="utf-8")
    assert d["decision"] in report
    if d["decision"] != "PASS":
        assert "PENDING" in report  # an unfinished gate must say what is pending, never read like a result
