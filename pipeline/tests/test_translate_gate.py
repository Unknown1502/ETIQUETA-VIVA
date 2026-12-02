"""Publish gate: status taxonomy, record invariants, package validation (SAFE-001, SAFE-002, SAFE-007).

All Spanish below is SYNTHETIC test input (placeholders or short numeric fragments). It is never product content.
Negative tests: unverified Spanish, wrong version, missing provenance, changed quantity, unauthorized approval, stale content.
"""
# ruff: noqa: E501

from __future__ import annotations

import copy
from typing import Any

import pytest

from ev_pipeline.translate.internal_provenance import internal_provenance_problems
from ev_pipeline.translate.package import FORBIDDEN_KEYS, build_package, content_hash, coverage, validate_package
from ev_pipeline.translate.records import Provenance, RecordInvariantError, TranslationRecord, text_sha
from ev_pipeline.translate.status import ALL_STATUSES, ELIGIBLE, SOURCE_OF, require_known, spanish_allowed
from ev_pipeline.translate.worker_projection import ProjectionError

LABEL_SHA = "a" * 64
PROV = Provenance("061842-00055-20250729", LABEL_SHA, "L:p1:s1", 1, (72.0, 80.0, 400.0, 92.0))
ES_PLACEHOLDER = "[SYNTHETIC-ES-ALPHA]"
INELIGIBLE = sorted(set(ALL_STATUSES) - ELIGIBLE)


def prov(i: int = 1) -> Provenance:
    return Provenance(PROV.label_file_id, LABEL_SHA, f"L:p1:s{i}", 1, PROV.bbox)


GUIDE = [
    {"entryId": "E1", "es": ES_PLACEHOLDER, "esSha256": text_sha(ES_PLACEHOLDER), "verification": {"status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-01-01"}},
    {"entryId": "E2", "es": ES_PLACEHOLDER, "esSha256": text_sha(ES_PLACEHOLDER), "verification": {"status": "NEEDS_MANUAL"}},
]


def exact(i: int = 1, entry: str = "E1") -> TranslationRecord:
    return TranslationRecord(f"L:p1:s{i}", "PRECAUTIONARY", None, "Keep the lid closed.", "VERIFIED_GUIDE_EXACT", prov(i), ES_PLACEHOLDER,
                             {"kind": "GUIDE_EXACT", "entryRefs": [entry], "esSha256": text_sha(ES_PLACEHOLDER)}, synthetic=True)


def human(i: int = 2, author: str = "u-trans", approvers: tuple[str, ...] = ("u-appr",)) -> TranslationRecord:
    return TranslationRecord(f"L:p1:s{i}", "PPE", None, "Wait 12 hours.", "HUMAN_REVIEWED", prov(i), "SYNTHETIC 12 horas",  # ev-allow-spanish: synthetic
                             {"kind": "HUMAN", "requestId": "req-1", "author": author, "translatorQualification": "tq-1",
                              "reviewer": approvers[0] if approvers else "u-appr", "reviewerQualification": "rq-1",
                              "review": {"actor": approvers[0] if approvers else "u-appr", "decision": "APPROVE"},
                              "approvers": list(approvers)}, synthetic=True)


def official(i: int = 3) -> TranslationRecord:
    return TranslationRecord(f"L:p1:s{i}", "ENV", None, "Do not contaminate water.", "VERIFIED_OFFICIAL_LABEL", prov(i), ES_PLACEHOLDER,
                             {"kind": "OFFICIAL_LABEL", "productId": "61842-55", "labelFileId": PROV.label_file_id,
                              "documentId": PROV.label_file_id, "documentVersionDate": "2025-07-29", "sourceUrl": "https://example.invalid/x.pdf",
                              "documentSha256": LABEL_SHA, "documentBytes": 1234, "extractionState": "EXTRACTED", "extractionMethod": "synthetic-test",
                              "labelSha256": LABEL_SHA, "enPage": 1, "enBbox": list(PROV.bbox), "esPage": 2, "esBbox": list(PROV.bbox),
                              "associatedBy": "system", "confirmedBy": "u-appr"}, synthetic=True)


def unavailable(i: int = 4) -> TranslationRecord:
    return TranslationRecord(f"L:p1:s{i}", "STORAGE", None, "Store in a cool place.", "UNAVAILABLE", prov(i), reasons=["no governed source"])


def pending(i: int = 5) -> TranslationRecord:
    return TranslationRecord(f"L:p1:s{i}", "STORAGE", None, "Keep dry.", "PENDING_REVIEW", prov(i),
                             candidate={"origin": "HUMAN_SUBMISSION", "es_text": "SYNTHETIC CANDIDATE"}, reasons=["awaiting approval"])


def package(records: list[TranslationRecord] | None = None, **kw: Any) -> dict[str, Any]:
    recs = records if records is not None else [exact(), human(), official(), unavailable(), pending()]
    gates = kw.pop("capability_gates", {"guideMatching": {"decision": "PASS", "resultSha256": "synthetic-test", "runId": "synthetic"}})
    return build_package(
        product={"productId": "61842-55", "name": "SYNTHETIC PRODUCT"},
        label={"labelFileId": PROV.label_file_id, "sha256": LABEL_SHA, "url": "https://example.invalid/x.pdf", "acceptedDate": "2025-07-29",
               "pages": 2, "complete": True, "unreadablePages": [], "versions": [PROV.label_file_id],
               "documentPath": f"labels/{PROV.label_file_id}.pdf", "documentSha256": LABEL_SHA, "documentBytes": 1234},
        records=recs, built_at="2026-01-01T00:00:00+00:00", guide={"edition": "STGPL-2e-2024-12"},
        capability_gates=gates, **kw)


def codes(pkg: dict[str, Any], guide: list[dict[str, Any]] | None = GUIDE) -> set[str]:
    return {p.code for p in validate_package(pkg, guide)}


def rehash(pkg: dict[str, Any]) -> dict[str, Any]:
    pkg["coverage"] = coverage([s["status"] for s in pkg["statements"]])
    pkg["contentHash"] = content_hash(pkg)
    return pkg


# ------------------------------------------------------------------ taxonomy
def test_exactly_four_statuses_may_carry_spanish() -> None:
    assert ELIGIBLE == {"VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED"}
    assert set(ALL_STATUSES) == ELIGIBLE | {"PENDING_REVIEW", "AMBIGUOUS", "UNAVAILABLE", "REJECTED", "STALE_VERSION"}
    assert set(SOURCE_OF) == ELIGIBLE


@pytest.mark.parametrize("status", INELIGIBLE)
def test_ineligible_statuses_never_pass_the_gate(status: str) -> None:
    assert not spanish_allowed(status)


@pytest.mark.parametrize("status", ["", "verified_exact", "APPROVED", "VERIFIED", None])
def test_unknown_status_fails_closed(status: str | None) -> None:
    assert not spanish_allowed(status)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        require_known(status)  # type: ignore[arg-type]


# ------------------------------------------------------------------ record invariants (cannot be constructed wrongly)
@pytest.mark.parametrize("status", INELIGIBLE)
def test_spanish_cannot_be_attached_to_an_ineligible_record(status: str) -> None:
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", status, PROV, es_text=ES_PLACEHOLDER)


@pytest.mark.parametrize("status", sorted(ELIGIBLE))
def test_an_eligible_record_needs_spanish_and_the_matching_source(status: str) -> None:
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", status, PROV, es_text=None, source={"kind": SOURCE_OF[status]})
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", status, PROV, es_text=ES_PLACEHOLDER, source={"kind": "WRONG"})
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", status, PROV, es_text=ES_PLACEHOLDER, source={})


def test_an_eligible_record_without_label_provenance_is_refused() -> None:
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", "HUMAN_REVIEWED", Provenance("", "", "s", 1, (0, 0, 1, 1)), ES_PLACEHOLDER, {"kind": "HUMAN"})


def test_an_eligible_record_cannot_also_carry_an_unapproved_candidate() -> None:
    with pytest.raises(RecordInvariantError):
        TranslationRecord("s", "PPE", None, "Wear gloves.", "HUMAN_REVIEWED", PROV, ES_PLACEHOLDER, {"kind": "HUMAN"}, candidate={"es_text": "x"})


@pytest.mark.parametrize("status", INELIGIBLE)
def test_published_view_withholds_spanish_even_if_a_record_is_mutated_after_construction(status: str) -> None:
    r = exact()
    r.status = status  # bypasses the constructor invariants, as a bug or a careless caller could
    pub = r.published()
    assert pub["es"] is None and pub["esSha256"] is None and "source" not in pub
    assert ES_PLACEHOLDER not in str(pub)


def test_published_view_never_exposes_a_candidate_or_reviewer_notes() -> None:
    pub = pending().published()
    assert pub["es"] is None and pub["esSha256"] is None and "candidate" not in pub and "source" not in pub
    assert "SYNTHETIC CANDIDATE" not in str(pub)
    assert set(pub) & FORBIDDEN_KEYS == set()


# ------------------------------------------------------------------ package: valid
def test_a_well_formed_mixed_package_validates() -> None:
    pkg = package()
    assert validate_package(pkg, GUIDE) == []
    assert pkg["synthetic"] is True, "synthetic records must flag the package"
    assert "SYNTHETIC CANDIDATE" not in str(pkg)


def test_g1_incomplete_blocks_only_guide_derived_worker_spanish() -> None:
    incomplete = {"guideMatching": {"decision": "INCOMPLETE", "resultSha256": "real-result-hash", "runId": "r"}}
    guide_pkg = package([exact()], capability_gates=incomplete)
    assert "G1_GUIDE_GATE" in codes(guide_pkg)
    independent = package([human(), official(), unavailable()], capability_gates=incomplete)
    assert validate_package(independent, GUIDE) == [], validate_package(independent, GUIDE)


def test_package_gate_evidence_must_equal_the_current_g1_result() -> None:
    pkg = package([exact()])
    problems = validate_package(pkg, GUIDE, current_g1_decision="INCOMPLETE", current_g1_sha256="real")
    assert {p.code for p in problems} >= {"CAPABILITY_GATE_EVIDENCE", "G1_GUIDE_GATE"}
    independent = package([human(), official()], capability_gates={"guideMatching": {"decision": "INCOMPLETE", "resultSha256": "real"}})
    assert validate_package(independent, GUIDE, current_g1_decision="INCOMPLETE", current_g1_sha256="real") == []


def test_missing_or_invalid_capability_gate_fails_closed() -> None:
    pkg = package([unavailable()])
    del pkg["capabilityGates"]
    assert "MISSING_FIELD" in codes(pkg)
    pkg2 = package([unavailable()], capability_gates={"guideMatching": {"decision": "APP_TESTS_PASS"}})
    assert "CAPABILITY_GATE" in codes(pkg2)


def test_real_shaped_package_with_no_spanish_validates_and_reports_zero_coverage() -> None:
    pkg = package([unavailable(1), unavailable(2)])
    assert validate_package(pkg, GUIDE) == [] and pkg["synthetic"] is False
    assert pkg["coverage"]["untranslated"]["count"] == 2
    assert all(pkg["coverage"][k]["count"] == 0 for k in ("guideExact", "officialLabelTranslation", "humanReviewed", "template"))


# ------------------------------------------------------------------ package: negative tests
def test_spanish_added_to_an_unavailable_statement_is_rejected() -> None:
    pkg = package()
    st = next(s for s in pkg["statements"] if s["status"] == "UNAVAILABLE")
    st["es"], st["esSha256"] = ES_PLACEHOLDER, text_sha(ES_PLACEHOLDER)
    assert "SPANISH_ON_INELIGIBLE" in codes(rehash(pkg))


@pytest.mark.parametrize("status", INELIGIBLE)
def test_spanish_under_every_ineligible_status_is_rejected(status: str) -> None:
    pkg = package()
    st = pkg["statements"][0]
    st["status"] = status
    assert "SPANISH_ON_INELIGIBLE" in codes(rehash(pkg))


def test_a_package_edited_after_build_fails_its_hash() -> None:
    pkg = package()
    pkg["statements"][0]["en"] = "Keep the lid open."
    assert "HASH_MISMATCH" in codes(pkg)


def test_changed_spanish_text_with_stale_hash_is_rejected() -> None:
    pkg = package()
    pkg["statements"][0]["es"] = "[SYNTHETIC-ES-BETA]"
    assert "ES_HASH" in codes(rehash(pkg))


def test_exact_match_against_an_unverified_guide_entry_is_rejected() -> None:
    assert "GUIDE_UNVERIFIED" in codes(package([exact(entry="E2")]))


def test_exact_match_whose_spanish_differs_from_the_guide_entry_is_rejected() -> None:
    pkg = package([exact()])
    st = pkg["statements"][0]
    st["es"], st["esSha256"] = "[SYNTHETIC-ES-OTHER]", text_sha("[SYNTHETIC-ES-OTHER]")
    assert "GUIDE_TEXT" in codes(rehash(pkg))


def test_exact_match_to_an_unknown_guide_entry_is_rejected() -> None:
    assert "GUIDE_REF" in codes(package([exact(entry="NOPE")]))


def test_official_translation_from_a_different_label_file_is_rejected() -> None:
    pkg = package([official()])
    pkg["statements"][0]["source"]["labelSha256"] = "b" * 64
    assert "OFFICIAL_IDENTITY" in codes(rehash(pkg))


def test_official_translation_needs_a_distinct_human_confirmer_and_the_spanish_page() -> None:
    """DEC-036: the human confirmation is proven on the INTERNAL record (`confirmedBy` never reaches a worker); the page evidence stays worker-visible."""
    r = official()
    r.source["confirmedBy"] = r.source["associatedBy"]
    assert any(p.startswith("OFFICIAL_CONFIRMATION") for p in internal_provenance_problems(r))
    r2 = official()
    r2.source.pop("confirmedBy")
    assert any(p.startswith("OFFICIAL_CONFIRMATION") for p in internal_provenance_problems(r2))
    assert internal_provenance_problems(official()) == []
    r3 = official()
    r3.source.pop("esPage")
    with pytest.raises(ProjectionError, match="esPage"):  # the worker projection refuses to build a source without the Spanish page evidence
        package([r3])
    pkg = package([official()])
    del next(s for s in pkg["statements"] if s["status"] == "VERIFIED_OFFICIAL_LABEL")["source"]["esPage"]
    assert "WORKER_SOURCE" in codes(rehash(pkg))  # and a package edited after the fact is rejected by the validator


@pytest.mark.parametrize(("author", "approvers"), [("u1", ("u1",)), ("u1", ()), ("", ("u2",))])
def test_human_reviewed_without_a_different_approver_is_rejected(author: str, approvers: tuple[str, ...]) -> None:
    """Separation of duties is proven on the INTERNAL record before projection (DEC-036); a worker package carries no author or approver."""
    assert any(p.startswith("SEPARATION_OF_DUTIES") for p in internal_provenance_problems(human(author=author, approvers=approvers)))
    assert internal_provenance_problems(human()) == []


def test_changed_number_in_a_human_translation_is_rejected_at_the_gate() -> None:
    pkg = package([human()])
    st = pkg["statements"][0]
    st["es"] = "SYNTHETIC 24 horas"  # ev-allow-spanish: synthetic
    st["esSha256"] = text_sha(st["es"])
    assert "QUANTITY_MISMATCH" in codes(rehash(pkg))


def test_changed_unit_is_rejected_at_the_gate() -> None:
    pkg = package([human()])
    st = pkg["statements"][0]
    st["es"] = "SYNTHETIC 12 minutos"  # ev-allow-spanish: synthetic
    st["esSha256"] = text_sha(st["es"])
    assert "QUANTITY_MISMATCH" in codes(rehash(pkg))


def test_missing_page_or_bbox_on_eligible_content_is_rejected() -> None:
    pkg = package([exact()])
    pkg["statements"][0]["bbox"] = None
    assert "PROVENANCE" in codes(rehash(pkg))


@pytest.mark.parametrize("key", sorted(FORBIDDEN_KEYS))
def test_forbidden_keys_anywhere_in_the_package_are_rejected(key: str) -> None:
    pkg = package()
    pkg["statements"][3][key] = "leak"
    assert "FORBIDDEN_KEY" in codes(rehash(pkg))


def test_template_content_is_refused_because_no_template_is_verified() -> None:
    r = TranslationRecord("s", "PPE", None, "Wear gloves.", "VERIFIED_GUIDE_TEMPLATE", PROV, ES_PLACEHOLDER, {"kind": "GUIDE_TEMPLATE"})
    assert "TEMPLATE_UNSUPPORTED" in codes(package([r]))


def test_duplicate_statement_ids_and_missing_identity_are_rejected() -> None:
    assert "DUPLICATE_ID" in codes(package([unavailable(1), unavailable(1)]))
    pkg = package()
    pkg["label"]["sha256"] = ""
    assert "LABEL_IDENTITY" in codes(rehash(pkg))
    pkg2 = package()
    pkg2["product"]["productId"] = ""
    assert "PRODUCT_IDENTITY" in codes(rehash(pkg2))


def test_synthetic_content_in_an_unflagged_package_is_rejected() -> None:
    pkg = package()
    pkg["synthetic"] = False
    assert "SYNTHETIC_FLAG" in codes(rehash(pkg))


def test_unknown_status_in_a_package_is_rejected() -> None:
    pkg = package()
    pkg["statements"][3]["status"] = "APPROVED"
    assert "UNKNOWN_STATUS" in codes(rehash(pkg))


def test_missing_top_level_fields_are_reported_not_crashed_on() -> None:
    pkg = package()
    del pkg["label"]
    assert "MISSING_FIELD" in codes(pkg)


# ------------------------------------------------------------------ coverage is per source, never combined
def test_coverage_reports_each_source_separately_and_has_no_combined_figure() -> None:
    cov = package()["coverage"]
    assert cov["statements"] == 5
    for k in ("guideExact", "officialLabelTranslation", "humanReviewed", "untranslated", "awaitingReview"):
        assert cov[k]["count"] == 1 and cov[k]["percentOfStatements"] == 20.0
    assert not {"overall", "total", "totalPercent", "combined"} & set(cov)


def test_coverage_with_no_statements_has_no_percentages() -> None:
    cov = coverage([])
    assert cov["guideExact"]["percentOfStatements"] is None


def test_a_combined_figure_added_to_coverage_is_rejected() -> None:
    pkg = package()
    pkg["coverage"] = {**pkg["coverage"], "overall": 80.0}
    pkg["contentHash"] = content_hash(pkg)
    assert "COVERAGE" in codes(pkg)


def test_declared_coverage_must_match_the_statements() -> None:
    pkg = package()
    pkg["coverage"] = copy.deepcopy(pkg["coverage"])
    pkg["coverage"]["guideExact"]["count"] = 99
    pkg["contentHash"] = content_hash(pkg)
    assert "COVERAGE" in codes(pkg)
