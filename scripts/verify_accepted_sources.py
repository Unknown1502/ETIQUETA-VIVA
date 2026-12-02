"""Read-only integrity check of the accepted real-source data. Writes nothing; prints one JSON report.

Checks the restricted review-candidate file against the accepted evidence packet, the generated static catalog against the source
metadata, and records SHA-256/bytes of every file involved. It never approves, edits or generates Spanish.

Usage: python scripts/verify_accepted_sources.py
Exit code: 0 when every check passes, 1 otherwise.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from ev_pipeline.release.accepted_catalog import DERIVED_DIR, DERIVED_NAME, LANNATE_ID, PARAQUAT_ID, reviewer_import, verify_packet  # noqa: E402
from ev_pipeline.util import portable_canonical, pretty_json, sha256_text  # noqa: E402

RECORDED_REVIEW_IMPORT_HASH = "1fda0509835db766abb393f805da581c72b7d4575a306c4ac7f2217cf7f88482"  # build output, 2026-11-27 18:52
RECORDED_CATALOG_HASH = "b912f656786cc235cb1e423a5efdd3ca98e4bdb36ae7b2068ac29a97ee97779b"  # N4 rebuild (pre-N4: d644fb85…)
PACKET = ROOT / "reports" / "release" / "source-candidates" / PARAQUAT_ID
REVIEW_FILE = ROOT / "data" / "review-candidates" / f"{PARAQUAT_ID}.json"
PUBLIC = ROOT / "app" / "public" / "data"
REVIEW_FIELDS = ("reviewerName", "reviewerQualification", "decision", "disagreementNote", "secondReviewerName", "secondDecision", "decidedAt")


def _file(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    return {"path": path.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main() -> int:
    checks: dict[str, bool] = {}
    notes: list[str] = []
    files = [REVIEW_FILE, PACKET / "metadata.json", PACKET / "row-candidates.csv", PACKET / "paragraphs.csv",
             *sorted((PACKET / "pages").glob("page-*.png")),
             ROOT / "benchmark" / "g1" / "corpus" / "pdfs" / f"{PARAQUAT_ID}.pdf",
             ROOT / "benchmark" / "g1" / "corpus" / "manifest.json",
             ROOT / "benchmark" / "g1" / "results" / "g1-results.json",
             ROOT / "data" / "source-documents" / LANNATE_ID / f"{LANNATE_ID}.pdf",
             ROOT / "data" / "source-documents" / LANNATE_ID / "metadata.json",
             ROOT / "data" / "source-documents" / LANNATE_ID / "ppls-352-384.json",
             ROOT / DERIVED_DIR / DERIVED_NAME, ROOT / DERIVED_DIR / "metadata.json",
             ROOT / "data" / "registration-relationships" / "relationships.json",
             PUBLIC / "index.json", *sorted((PUBLIC / "labels").glob("*.pdf")), *sorted((PUBLIC / "packages").rglob("*.json"))]
    hashes = [_file(p) for p in files]

    # ---- review-candidate file versus the packet
    evidence = verify_packet(ROOT)  # raises on PDF hash, pair count, status or reviewer-field drift in the packet itself
    with (PACKET / "row-candidates.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    raw = REVIEW_FILE.read_bytes()
    doc = json.loads(raw)
    stored = doc.get("integritySha256")
    recomputed = sha256_text(portable_canonical({k: v for k, v in doc.items() if k != "integritySha256"}))
    expected = reviewer_import(evidence)  # in memory only; nothing is written
    checks["review.integrity_hash_self_consistent"] = stored == recomputed
    checks["review.integrity_hash_equals_recorded_build"] = stored == RECORDED_REVIEW_IMPORT_HASH
    checks["review.content_equals_builder_output_from_packet"] = doc == expected
    # Path.write_text on Windows translates "\n" to "\r\n"; compare the serialisation, and report line endings separately.
    checks["review.bytes_equal_builder_serialisation_after_crlf_normalisation"] = raw.replace(b"\r\n", b"\n") == pretty_json(expected).encode("utf-8")
    line_endings = {"crlf": raw.count(b"\r\n"), "lfOnly": raw.count(b"\n") - raw.count(b"\r\n")}
    cands = doc["candidates"]
    checks["review.exactly_35_candidates"] = len(cands) == 35
    checks["review.35_unique_pair_ids"] = len({c["pairId"] for c in cands}) == 35
    checks["review.35_unique_page_table_row"] = len({(c["page"], c["table"], c["row"]) for c in cands}) == 35
    by_text: dict[tuple[str, str], list[str]] = {}
    for c in cands:
        by_text.setdefault((c["enTextVerbatim"], c["esTextVerbatim"]), []).append(c["pairId"])
    unique_text_pairs = len(by_text)
    duplicate_text = [ids for ids in by_text.values() if len(ids) > 1]  # same printed row at two locations; each location is reviewed
    checks["review.all_HUMAN_REVIEW_REQUIRED"] = {c["status"] for c in cands} == {"HUMAN_REVIEW_REQUIRED"}
    checks["review.human_fields_empty"] = all(
        c["firstReview"] is None and c["independentReview"] is None and c["disagreement"] is None and c["adjudication"] is None for c in cands)
    checks["review.none_worker_display_eligible"] = all(c["workerDisplayEligible"] is False for c in cands)
    checks["review.all_linked_to_2018_supplement"] = {c["sourceDocumentId"] for c in cands} == {f"{PARAQUAT_ID}-supplement-2018-08-31"}
    field_map = (("pairId", "pairId", str), ("page", "page", int), ("table", "table", int), ("row", "row", int),
                 ("enTextVerbatim", "enTextVerbatim", str), ("esTextVerbatim", "esTextVerbatim", str), ("proposedBy", "proposedBy", str))
    mismatches = [(r["pairId"], cf) for r, c in zip(rows, cands, strict=True) for cf, rf, cast in field_map if c[cf] != cast(r[rf])]
    checks["review.every_field_equals_packet_csv_row"] = not mismatches
    checks["review.text_hashes_match_text"] = all(
        c["enSha256"] == sha256_text(c["enTextVerbatim"]) and c["esSha256"] == sha256_text(c["esTextVerbatim"]) for c in cands)
    checks["packet.csv_reviewer_columns_empty"] = all(not r.get(f) for r in rows for f in REVIEW_FIELDS)
    checks["packet.csv_all_HUMAN_REVIEW_REQUIRED"] = {r["status"] for r in rows} == {"HUMAN_REVIEW_REQUIRED"}

    # ---- worker packages carry no candidate Spanish
    spanish = [r["esTextVerbatim"] for r in rows]
    leaked: list[str] = []
    for path in [PUBLIC / "index.json", *sorted((PUBLIC / "packages").rglob("*.json"))]:
        text = json.dumps(json.loads(path.read_text(encoding="utf-8")), ensure_ascii=False)
        leaked += [f"{path.name}:{r['pairId']}" for r, es in zip(rows, spanish, strict=True) if es and es in text]
    checks["packages.no_candidate_spanish"] = not leaked
    index = json.loads((PUBLIC / "index.json").read_text(encoding="utf-8"))
    checks["catalog.index_hash_equals_recorded_build"] = index.get("indexHash") == RECORDED_CATALOG_HASH
    products = {p["productId"]: p for p in index["products"]}
    checks["catalog.label_bytes_field_matches_disk"] = all(
        (PUBLIC / label["path"]).stat().st_size == label["bytes"] for p in index["products"] for label in p["labels"])
    pkgs = {pid: json.loads((PUBLIC / p["labels"][0]["path"]).read_text(encoding="utf-8")) for pid, p in products.items()}
    statements = pkgs["87290-35"]["statements"]
    checks["packages.paraquat_35_pending_english_only"] = (
        len(statements) == 35 and {s["status"] for s in statements} == {"PENDING_REVIEW"} and all(s["es"] is None for s in statements))
    checks["packages.paraquat_english_equals_packet"] = [s["en"] for s in statements] == [r["enTextVerbatim"] for r in rows]
    checks["packages.no_approved_spanish_anywhere"] = all(s.get("es") is None for p in pkgs.values() for s in p["statements"])

    # ---- identity and provenance
    meta = json.loads((PACKET / "metadata.json").read_text(encoding="utf-8"))
    para = products["87290-35"]
    derived_meta = json.loads((ROOT / DERIVED_DIR / "metadata.json").read_text(encoding="utf-8"))
    para_label = pkgs["87290-35"]["label"]
    checks["identity.paraquat_matches_packet_metadata"] = (
        para["name"] == meta["productName"] and para["productId"] == meta["eparegNo"]
        and para["labels"][0]["labelFileId"] + ".pdf" == meta["latestPdfInRecordedPpls"]
        and para["labels"][0]["acceptedDate"] == meta["labelAcceptedDate"] and para_label["sha256"] == meta["sha256"])
    # N4: the worker document is the derived pages 1-40 extract (own hash), bound to the composite container it was taken from.
    extract = PUBLIC / para["labels"][0]["documentPath"]
    checks["derived.worker_document_is_pages_1_40_extract"] = (
        para["labels"][0]["documentPath"] == f"labels/{DERIVED_NAME}" and extract.is_file()
        and hashlib.sha256(extract.read_bytes()).hexdigest() == para["labels"][0]["documentSha256"] == para_label["documentSha256"] == derived_meta["sha256"]
        and extract.stat().st_size == para["labels"][0]["documentBytes"] == derived_meta["bytes"] and derived_meta["pageCount"] == 40
        and para_label.get("documentKind") == "DERIVED_PAGE_EXTRACT" and para_label.get("documentParentSha256") == meta["sha256"]
        and para_label.get("documentPageRange") == [1, 40] and derived_meta["parentPageRange"] == [1, 40]
        and derived_meta["excludedParentPages"] == [41, 49] and derived_meta["sha256"] != meta["sha256"])
    public_files = [p for p in PUBLIC.rglob("*") if p.is_file()]
    checks["derived.composite_absent_from_worker_data"] = not any(
        p.name == f"{PARAQUAT_ID}.pdf" or hashlib.sha256(p.read_bytes()).hexdigest() == meta["sha256"] for p in public_files)
    evidence_files = sorted(p.relative_to(PUBLIC).as_posix() for p in (PUBLIC / "evidence").rglob("*") if p.is_file())
    referenced = sorted(s["evidence"]["cropPath"] for s in statements if s.get("evidence", {}).get("cropPath"))
    checks["evidence.only_referenced_english_crops_published"] = (
        evidence_files == referenced and len(referenced) == 35 and all("/crops/en/" in p for p in evidence_files)
        and all(s["evidence"]["pageImagePath"] is None for s in statements))
    main_doc, supplement = para["sourceDocuments"]
    checks["provenance.main_and_supplement_separate"] = (
        main_doc["documentId"] != supplement["documentId"] and main_doc["documentDate"] == "2022-08-24"
        and supplement["documentDate"] == "2018-08-31" and supplement["approvalNotationDate"] == "2018-11-14"
        and main_doc["pageRange"] == [1, 40] and supplement["pageRange"] == [41, 49])
    checks["provenance.container_hash_named_and_digests_separate"] = (
        main_doc["containerSha256"] == supplement["containerSha256"] == meta["sha256"] and "sha256" not in main_doc and "sha256" not in supplement
        and main_doc["pageContentDigest"]["sha256"] != supplement["pageContentDigest"]["sha256"]
        and main_doc["pageContentDigest"]["isOriginalFileHash"] is False and supplement["workerAccess"] == "REVIEWER_ONLY"
        and main_doc["derivedExtract"]["sha256"] == derived_meta["sha256"] and "derivedExtract" not in supplement)
    notes.append("Main label and 2018 supplement are page ranges of one PPLS PDF: they share one containerSha256 and each has a "
                 "pageContentDigest (a derived identifier, not an original-file hash). Workers receive the derived pages 1-40 extract only.")
    ppls = json.loads((ROOT / "data" / "source-documents" / LANNATE_ID / "ppls-352-384.json").read_text(encoding="utf-8"))["items"][0]
    lan = products["61842-55"]
    lan_pdf = next(f for f in ppls["pdffiles"] if f["pdffile"] == f"{LANNATE_ID}.pdf")
    checks["identity.lannate_matches_ppls_snapshot"] = (
        lan["productId"] == ppls["eparegno"] and lan["name"] == ppls["productname"]
        and lan_pdf["pdffile_accepted_date"] == "July 29, 2025" and lan["labels"][0]["acceptedDate"] == "2025-07-29")
    transfers = [t["previous_eparegno"] for t in ppls.get("transfer_history", [])]
    typed = {r["fromRegNo"]: r for r in lan.get("relationships", []) if r["type"] == "TRANSFER"}
    # N4: every PPLS transfer is a typed TRANSFER relationship with its source date and previous company (the number may also be a
    # search alias, but the UI names the relationship and never treats it as the product's own number).
    checks["identity.transfers_are_typed_relationships"] = bool(transfers) and all(
        t in typed and typed[t]["toRegNo"] == ppls["eparegno"] and typed[t]["transferDateStatus"] == "SOURCE_PROVIDED"
        and typed[t]["previousCompany"] for t in transfers)
    rel_doc = json.loads((ROOT / "data" / "registration-relationships" / "relationships.json").read_text(encoding="utf-8"))
    checks["catalog.relationships_equal_n3_artifact"] = all(
        p.get("relationships") == rel_doc["relationships"][pid] and pkgs[pid]["product"].get("relationships") == rel_doc["relationships"][pid]
        for pid, p in products.items())
    checks["packages.paraquat_bbox_is_statement_cell_not_full_page"] = all(
        tuple(s["bbox"]) != (0.0, 0.0, 612.0, 792.0) and s["bbox"] == s["evidence"]["bbox"] for s in statements)
    checks["catalog.document_bytes_field_matches_disk"] = all(
        (PUBLIC / label["documentPath"]).stat().st_size == label["documentBytes"] for p in index["products"] for label in p["labels"])
    checks["lannate.ocr_required_preserved"] = (
        pkgs["61842-55"]["label"]["complete"] is False and pkgs["61842-55"]["label"]["unreadablePages"] == list(range(3, 34))
        and pkgs["61842-55"]["statements"] == [])
    g1 = json.loads((ROOT / "benchmark" / "g1" / "results" / "g1-results.json").read_text(encoding="utf-8"))
    manifest_sha = hashlib.sha256((ROOT / "benchmark" / "g1" / "corpus" / "manifest.json").read_bytes()).hexdigest()
    checks["g1.decision_INCOMPLETE"] = g1["decision"] == "INCOMPLETE"
    checks["g1.corpus_manifest_hash_equals_results"] = manifest_sha == g1.get("corpusManifestSha256")

    report = {"schemaVersion": "1.0.0", "ok": all(checks.values()), "checks": checks, "mismatches": mismatches[:20],
              "leakedSpanish": leaked[:20], "uniqueTextAssociations": unique_text_pairs, "duplicateTextPairIds": duplicate_text,
              "reviewFileLineEndings": line_endings, "notes": notes, "files": hashes}
    sys.stdout.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
