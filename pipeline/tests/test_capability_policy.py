"""ADR-001/002 policy locks: G1 remains separate and application success cannot change or infer it."""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

from ev_pipeline.translate.package import coverage, validate_package

ROOT = Path(__file__).resolve().parents[2]
G1 = ROOT / "benchmark" / "g1" / "results" / "g1-results.json"
FROZEN = ROOT / "benchmark" / "g1" / "corpus" / "FROZEN.json"
FROZEN_SUM = ROOT / "benchmark" / "g1" / "corpus" / "FROZEN.sha256"


def test_g1_is_still_incomplete_and_human_metrics_are_null() -> None:
    doc = json.loads(G1.read_text(encoding="utf-8"))
    assert doc["decision"] == "INCOMPLETE" and doc["annotationComplete"] is False
    for k in ("coverage", "macroCoverage", "precision", "extractionRecall", "attainableCeiling", "dangerWarningCoverage"):
        assert doc["metrics"][k] is None, k
    assert doc["guideVerifiedEntries"] == 0 and doc["labelsWithGold"] == 0


def test_original_g1_threshold_is_exactly_sixty_percent() -> None:
    path = ROOT / "benchmark" / "g1" / "metrics.py"
    spec = importlib.util.spec_from_file_location("g1_metrics_policy", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.THRESHOLD == 0.60


def test_frozen_manifest_matches_its_recorded_hash() -> None:
    expected = FROZEN_SUM.read_text(encoding="utf-8").strip().split()[0]
    assert hashlib.sha256(FROZEN.read_bytes()).hexdigest() == expected


def test_application_tests_and_capability_gates_cannot_write_or_infer_g1_pass() -> None:
    before = G1.read_bytes()
    independent = {
        "schemaVersion": "1.0.0", "synthetic": False, "product": {"productId": "1-1", "name": "x"},
        "label": {"labelFileId": "L", "sha256": "a" * 64, "url": "https://example.invalid/L.pdf", "acceptedDate": "2026-01-01", "pages": 1,
                  "complete": True, "unreadablePages": [], "versions": ["L"],
                  "documentPath": "labels/L.pdf", "documentSha256": "a" * 64, "documentBytes": 123},
        "guide": {"edition": "STGPL-2e-2024-12"},
        "capabilityGates": {"guideMatching": {"decision": "INCOMPLETE", "resultSha256": hashlib.sha256(before).hexdigest()}},
        "builtAt": "2026-01-01T00:00:00+00:00", "statements": [], "coverage": coverage([]), "contentHash": "",
    }
    # A package with no Guide content may be developed while G1 is incomplete. Validation cannot mutate the benchmark file.
    from ev_pipeline.translate.package import content_hash

    independent["contentHash"] = content_hash(independent)
    assert validate_package(independent, [], current_g1_decision="INCOMPLETE", current_g1_sha256=hashlib.sha256(before).hexdigest()) == []
    assert G1.read_bytes() == before


def test_per_source_metrics_have_no_combined_coverage() -> None:
    c = coverage(["VERIFIED_GUIDE_EXACT", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED", "UNAVAILABLE"])
    assert c["guideExact"]["count"] == c["officialLabelTranslation"]["count"] == c["humanReviewed"]["count"] == 1
    assert not {"overall", "combined", "totalPercent"} & set(c)


def test_unverified_guide_entries_are_not_in_the_strict_index() -> None:
    from ev_pipeline.match.index import build_index

    entries = json.loads((ROOT / "data" / "guide" / "STGPL-2e-2024-12" / "entries.json").read_text(encoding="utf-8"))["entries"]
    assert all((e.get("verification") or {}).get("status") != "VERIFIED" for e in entries)
    idx = build_index(entries, hypothetical=False)
    assert idx.n_entries == 0 and idx.exact == {}
