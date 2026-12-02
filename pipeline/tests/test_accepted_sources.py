"""Accepted real-source integration milestone. These tests never approve the 35 candidate associations and never modify G1."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ev_pipeline.release.accepted_catalog import (
    LANNATE_SHA,
    PARAQUAT_ID,
    PARAQUAT_SHA,
    build,
    reviewer_import,
    verify_packet,
)
from ev_pipeline.translate.package import validate_package

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "app" / "public" / "data"
REAL_REVIEW = ROOT / "data" / "review-candidates" / f"{PARAQUAT_ID}.json"  # read only in tests


def _index() -> dict:
    return json.loads((PUBLIC / "index.json").read_text(encoding="utf-8"))


def _package(product_id: str) -> dict:
    product = next(item for item in _index()["products"] if item["productId"] == product_id)
    return json.loads((PUBLIC / product["labels"][0]["path"]).read_text(encoding="utf-8"))


def test_real_paraquat_pdf_matches_the_frozen_evidence_packet() -> None:
    evidence = verify_packet(ROOT)
    assert evidence["paraquatPdf"].stat().st_size == 995_406
    assert hashlib.sha256(evidence["paraquatPdf"].read_bytes()).hexdigest() == PARAQUAT_SHA
    assert evidence["paraquatMetadata"]["frozenCorpusSha256"] == PARAQUAT_SHA


def test_static_catalog_has_correct_primary_product_identity_and_source() -> None:
    index = _index()
    product = next(item for item in index["products"] if item["productId"] == "87290-35")
    assert product["name"] == "WILLOWOOD PARAQUAT CONCENTRATE"
    assert product["decisionNumber"] == "578845" and product["signalWord"] == "DANGER" and product["restrictedUse"] is True
    assert product["labels"][0]["labelFileId"] == PARAQUAT_ID and product["labels"][0]["acceptedDate"] == "2022-08-24"
    assert product["dataMode"] == "PREBUILT_STATIC" and product["lastRefreshedAt"] == "2026-11-26"
    assert index["livePplsStatus"] == "OPTIONAL_UNAVAILABLE_AT_BUILD"


def test_main_label_and_bilingual_supplement_have_separate_versions() -> None:
    product = next(item for item in _index()["products"] if item["productId"] == "87290-35")
    main, supplement = product["sourceDocuments"]
    assert (main["kind"], main["documentDate"], main["pageRange"]) == ("MAIN_LABEL_FILE", "2022-08-24", [1, 40])
    assert (supplement["kind"], supplement["documentDate"], supplement["approvalNotationDate"], supplement["pageRange"]) == (
        "BILINGUAL_SUPPLEMENTAL_MATERIAL", "2018-08-31", "2018-11-14", [41, 49]
    )
    assert "does not claim" in supplement["provenanceNote"] and "newly approved in 2022" in supplement["provenanceNote"]
    # N4: the container hash is named as such; the page-content digest and the derived extract are separate identifiers.
    assert main["containerSha256"] == supplement["containerSha256"] == PARAQUAT_SHA  # related sections in one preserved PPLS file
    assert main["containerBytes"] == supplement["containerBytes"] == 995_406
    assert "sha256" not in main and "bytes" not in main and "sha256" not in supplement and "bytes" not in supplement
    assert (main["workerAccess"], supplement["workerAccess"]) == ("ALLOWED", "REVIEWER_ONLY")
    for doc in (main, supplement):
        digest = doc["pageContentDigest"]
        assert digest["isOriginalFileHash"] is False and digest["pages"] == doc["pageRange"] and digest["sha256"] != PARAQUAT_SHA
    assert main["pageContentDigest"]["sha256"] != supplement["pageContentDigest"]["sha256"]
    derived = main["derivedExtract"]
    assert (derived["kind"], derived["pageRange"], derived["parentContainerSha256"]) == ("DERIVED_PAGE_EXTRACT", [1, 40], PARAQUAT_SHA)
    assert derived["sha256"] != PARAQUAT_SHA and "derived extract" in derived["disclosure"] and "Not an independently published EPA file" in derived["disclosure"]
    assert "derivedExtract" not in supplement


def test_all_35_associations_remain_pending_with_empty_human_fields() -> None:
    evidence = verify_packet(ROOT)
    import_doc = reviewer_import(evidence)
    assert len(import_doc["candidates"]) == 35
    assert {candidate["status"] for candidate in import_doc["candidates"]} == {"HUMAN_REVIEW_REQUIRED"}
    assert all(candidate["workerDisplayEligible"] is False for candidate in import_doc["candidates"])
    assert all(candidate["firstReview"] is None and candidate["independentReview"] is None and candidate["adjudication"] is None for candidate in import_doc["candidates"])
    assert {candidate["sourceDocumentId"] for candidate in import_doc["candidates"]} == {f"{PARAQUAT_ID}-supplement-2018-08-31"}


def test_pending_spanish_is_absent_from_worker_package_but_all_english_rows_remain() -> None:
    evidence = verify_packet(ROOT)
    pkg = _package("87290-35")
    assert len(pkg["statements"]) == 35 and {statement["status"] for statement in pkg["statements"]} == {"PENDING_REVIEW"}
    assert all(statement["es"] is None and statement["esSha256"] is None and "source" not in statement for statement in pkg["statements"])
    assert [statement["en"] for statement in pkg["statements"]] == [row["enTextVerbatim"] for row in evidence["pairs"]]
    serialized = json.dumps(pkg, ensure_ascii=False)
    assert all(row["esTextVerbatim"] not in serialized for row in evidence["pairs"])
    assert pkg["coverage"]["awaitingReview"]["count"] == 35 and pkg["coverage"]["officialLabelTranslation"]["count"] == 0
    assert validate_package(pkg, [], current_g1_decision="INCOMPLETE", current_g1_sha256=pkg["capabilityGates"]["guideMatching"]["resultSha256"]) == []


def test_worker_document_is_the_derived_pages_1_40_extract_and_never_the_composite() -> None:
    from ev_pipeline.release.accepted_catalog import DERIVED_DIR, DERIVED_NAME
    from ev_pipeline.release.derived_extract import page_hashes

    index = _index()
    product = next(item for item in index["products"] if item["productId"] == "87290-35")
    label = product["labels"][0]
    path = PUBLIC / label["documentPath"]
    meta = json.loads((ROOT / DERIVED_DIR / "metadata.json").read_text(encoding="utf-8"))
    data = path.read_bytes()
    assert label["documentPath"] == f"labels/{DERIVED_NAME}" and data == (ROOT / DERIVED_DIR / DERIVED_NAME).read_bytes()
    assert len(data) == label["documentBytes"] == meta["bytes"] and hashlib.sha256(data).hexdigest() == label["documentSha256"] == meta["sha256"]
    assert label["documentSha256"] != PARAQUAT_SHA
    pkg_label = _package("87290-35")["label"]
    assert pkg_label["sha256"] == PARAQUAT_SHA  # the label file identity is unchanged; the extract has its own hash
    assert (pkg_label["documentKind"], pkg_label["documentParentSha256"], pkg_label["documentPageRange"]) == ("DERIVED_PAGE_EXTRACT", PARAQUAT_SHA, [1, 40])
    assert (pkg_label["documentSha256"], pkg_label["documentBytes"]) == (label["documentSha256"], label["documentBytes"])
    assert pkg_label["documentDisclosure"].startswith("Main label — derived extract, pages 1–40 of the source PDF.")
    # Physical pages 1-40 in order with the parent's page content; pages 41-49 (the 2018 bilingual supplement) are absent.
    parent = ROOT / "benchmark" / "g1" / "corpus" / "pdfs" / f"{PARAQUAT_ID}.pdf"
    extract_pages = page_hashes(data, range(1, 41))
    assert extract_pages == page_hashes(parent, range(1, 41)) == meta["pageContentSha256"]
    assert not set(page_hashes(parent, range(41, 50))) & set(extract_pages)
    import io

    import pdfplumber

    with pdfplumber.open(io.BytesIO(data)) as pdf:
        assert len(pdf.pages) == 40
    # The composite file is nowhere in the worker-facing public data, under any name.
    files = [p for p in PUBLIC.rglob("*") if p.is_file()]
    assert not any(p.name == f"{PARAQUAT_ID}.pdf" or hashlib.sha256(p.read_bytes()).hexdigest() == PARAQUAT_SHA for p in files)


def test_worker_evidence_assets_are_exactly_the_referenced_english_crops() -> None:
    pkg = _package("87290-35")
    referenced = {s["evidence"]["cropPath"]: s["evidence"]["cropSha256"] for s in pkg["statements"]}
    assert len(referenced) == 35 and all("/crops/en/" in path for path in referenced)
    assert all(s["evidence"]["pageImagePath"] is None and s["evidence"]["pageImageSha256"] is None for s in pkg["statements"])
    assert all(s["evidence"]["bbox"] == s["bbox"] for s in pkg["statements"])  # the statement box is the English cell, not the page
    published = {p.relative_to(PUBLIC).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in (PUBLIC / "evidence").rglob("*") if p.is_file()}
    assert published == referenced  # no Spanish crop, no page image, nothing unreferenced


def test_catalog_bytes_fields_match_the_files_on_disk() -> None:
    for product in _index()["products"]:
        for label in product["labels"]:
            assert (PUBLIC / label["path"]).stat().st_size == label["bytes"], label["path"]
            assert (PUBLIC / label["documentPath"]).stat().st_size == label["documentBytes"], label["documentPath"]


def test_genuine_lannate_replaces_placeholder_and_preserves_ocr_limit() -> None:
    index = _index()
    product = next(item for item in index["products"] if item["productId"] == "61842-55")
    label = product["labels"][0]
    pdf = PUBLIC / label["documentPath"]
    assert pdf.stat().st_size == 1_457_894 and pdf.stat().st_size != 68
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == LANNATE_SHA == label["documentSha256"]
    (doc,) = product["sourceDocuments"]
    assert (doc["containerSha256"], doc["containerBytes"], doc["workerAccess"], doc["extractionState"]) == (LANNATE_SHA, 1_457_894, "ALLOWED", "OCR_REQUIRED")
    assert "not evidence that the document contains no Spanish" in doc["provenanceNote"]  # unreadable text is not proof of absence
    pkg = _package("61842-55")
    assert pkg["label"]["complete"] is False and pkg["label"]["unreadablePages"] == list(range(3, 34))
    assert product["extractionStatus"] == "OCR_OR_PAGE_IMAGE_REVIEW_REQUIRED"
    assert pkg["statements"] == [] and pkg["coverage"]["officialLabelTranslation"]["count"] == 0


def _fingerprint(path: Path) -> tuple[int, int, str]:
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest()


def _tree(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(base.rglob("*")) if p.is_file()}


def test_static_catalog_build_does_not_need_the_live_epa_api(tmp_path: Path, monkeypatch) -> None:
    import socket

    monkeypatch.setattr(socket, "create_connection", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("network called")))
    real_review_before = _fingerprint(REAL_REVIEW)
    public_before = _tree(PUBLIC)
    result = build(ROOT, tmp_path / "data", review_dir=tmp_path / "review-candidates")
    assert result["products"] == 2 and result["paraquatPairs"] == 35
    assert (tmp_path / "data" / "index.json").is_file()
    assert (tmp_path / "review-candidates" / f"{PARAQUAT_ID}.json").is_file()
    # Regression: this test used to rewrite data/review-candidates/087290-00035-20220824.json (NEXT-RELEASE-BLOCKERS Task 2).
    assert _fingerprint(REAL_REVIEW) == real_review_before
    assert _tree(PUBLIC) == public_before


def test_catalog_build_is_deterministic_and_matches_the_committed_outputs(tmp_path: Path) -> None:
    first = build(ROOT, tmp_path / "a" / "data", review_dir=tmp_path / "a" / "review")
    second = build(ROOT, tmp_path / "b" / "data", review_dir=tmp_path / "b" / "review")
    assert first == second and _tree(tmp_path / "a") == _tree(tmp_path / "b")
    built = tmp_path / "a" / "data"
    index = json.loads((built / "index.json").read_text(encoding="utf-8"))
    for product in index["products"]:
        for label in product["labels"]:
            assert (built / label["path"]).stat().st_size == label["bytes"], label["path"]  # LF output on every OS
    assert not any(b"\r\n" in p.read_bytes() for p in (tmp_path / "a").rglob("*.json"))
    # The committed catalog and reviewer import carry the content hashes a fresh build from the packet produces, and the
    # committed public data is byte-identical to a fresh build (N4: no stale file, e.g. the former composite PDF, remains).
    assert first["catalogHash"] == _index()["indexHash"]
    assert _tree(built) == _tree(PUBLIC)
    assert first["reviewImportHash"] == json.loads(REAL_REVIEW.read_text(encoding="utf-8"))["integritySha256"]


def test_g1_history_and_threshold_are_unchanged_by_real_source_build() -> None:
    g1 = json.loads((ROOT / "benchmark" / "g1" / "results" / "g1-results.json").read_text(encoding="utf-8"))
    assert g1["decision"] == "INCOMPLETE" and g1["metrics"]["coverage"] is None
    metrics = (ROOT / "benchmark" / "g1" / "metrics.py").read_text(encoding="utf-8")
    assert "THRESHOLD = 0.60" in metrics
