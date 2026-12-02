"""Build the static real-source demonstration catalog from the accepted evidence packet.

This module does not extract, translate, edit or approve Spanish. It reads the packet's verbatim CSV fields, preserves every pair as
HUMAN_REVIEW_REQUIRED, and emits English-only worker packages plus a restricted reviewer import document. The source PDF and page
images remain authoritative.
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path
from typing import Any

from ev_pipeline.translate.package import build_package, content_hash, validate_package
from ev_pipeline.translate.records import Provenance, TranslationRecord
from ev_pipeline.util import portable_canonical, pretty_json, sha256_bytes, sha256_text

PARAQUAT_ID = "087290-00035-20220824"
LANNATE_ID = "061842-00055-20250729"
PARAQUAT_SHA = "63e1707609a5cc43044936082f82f7053c29995a8277634478a5913d94239ea6"
LANNATE_SHA = "e059bec7e83132eade0ed768e1ef76083ec5ee07b470b01e5aa3bc8fd8880add"
BUILT_AT = "2026-11-27T00:00:00+00:00"
DERIVED_DIR = f"data/source-documents/{PARAQUAT_ID}"
DERIVED_NAME = f"{PARAQUAT_ID}-main-p01-40.pdf"
EVIDENCE_DIR = f"data/source-evidence/{PARAQUAT_ID}"
RELATIONSHIPS = "data/registration-relationships/relationships.json"
DERIVED_DISCLOSURE = "Main label — derived extract, pages 1–40 of the source PDF. Not an independently published EPA file."


def derived_metadata(record: dict[str, Any]) -> dict[str, Any]:
    return {"schemaVersion": "1.0.0", "documentId": f"{PARAQUAT_ID}-main-2022-08-24", "documentDate": "2022-08-24",
            "fileName": DERIVED_NAME, "parentFile": f"benchmark/g1/corpus/pdfs/{PARAQUAT_ID}.pdf", **record}


class EvidenceError(RuntimeError):
    pass


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise EvidenceError(f"{path}: expected object")
    return value


def verify_packet(root: Path) -> dict[str, Any]:
    packet = root / "reports" / "release" / "source-candidates" / PARAQUAT_ID
    metadata = _read_json(packet / "metadata.json")
    pdf = root / "benchmark" / "g1" / "corpus" / "pdfs" / f"{PARAQUAT_ID}.pdf"
    raw = pdf.read_bytes()
    actual = sha256_bytes(raw)
    if actual != PARAQUAT_SHA or metadata.get("sha256") != actual or len(raw) != metadata.get("bytes"):
        raise EvidenceError("Paraquat PDF differs from the accepted evidence packet")
    with (packet / "row-candidates.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 35 or len({row["pairId"] for row in rows}) != 35:
        raise EvidenceError("accepted Paraquat packet must contain exactly 35 unique pairs")
    review_fields = ("reviewerName", "reviewerQualification", "decision", "disagreementNote", "secondReviewerName", "secondDecision", "decidedAt")
    if any(row.get("status") != "HUMAN_REVIEW_REQUIRED" or any(row.get(field) for field in review_fields) for row in rows):
        raise EvidenceError("accepted pairs must all remain HUMAN_REVIEW_REQUIRED with empty human fields")
    images = sorted((packet / "pages").glob("page-*.png"))
    if [int(path.stem[-2:]) for path in images] != [3, 4, 41, 42, 43, 44, 45, 46, 47, 48, 49]:
        raise EvidenceError("accepted Paraquat page-image set is incomplete")
    lannate_meta = _read_json(root / "data" / "source-documents" / LANNATE_ID / "metadata.json")
    lannate_pdf = root / str(lannate_meta["pdfPath"])
    lannate_raw = lannate_pdf.read_bytes()
    if sha256_bytes(lannate_raw) != LANNATE_SHA or len(lannate_raw) != 1_457_894:
        raise EvidenceError("genuine Lannate PDF hash/length mismatch")
    return {"paraquatMetadata": metadata, "paraquatPdf": pdf, "paraquatBytes": raw, "pairs": rows, "pageImages": images,
            "lannateMetadata": lannate_meta, "lannatePdf": lannate_pdf, "lannateBytes": lannate_raw}


def source_documents(metadata: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "schemaVersion": "1.0.0", "documentId": f"{PARAQUAT_ID}-main-2022-08-24", "kind": "MAIN_LABEL_FILE",
            "labelFileId": PARAQUAT_ID, "productId": "87290-35", "documentDate": "2022-08-24", "pageRange": [1, 40],
            "sourceUrl": metadata["sourceUrl"], "sha256": PARAQUAT_SHA, "bytes": 995_406,
            "provenanceNote": "Main PPLS label file accepted 2022-08-24 under EPA Decision 578845. Pages 1-2 are EPA correspondence; main labeling follows.",
        },
        {
            "schemaVersion": "1.0.0", "documentId": f"{PARAQUAT_ID}-supplement-2018-08-31", "kind": "BILINGUAL_SUPPLEMENTAL_MATERIAL",
            "labelFileId": PARAQUAT_ID, "productId": "87290-35", "documentDate": "2018-08-31", "approvalNotationDate": "2018-11-14",
            "pageRange": [41, 49], "containedInDocumentId": f"{PARAQUAT_ID}-main-2022-08-24", "sourceUrl": metadata["sourceUrl"],
            "sha256": PARAQUAT_SHA, "bytes": 995_406,
            "provenanceNote": "Related supplemental material identifies August 31, 2018 and carries an EPA Approved Nov. 14, 2018 notation. It is versioned separately; this import does not claim the Spanish wording was newly approved in 2022 or separately reviewed as a translation.",
        },
    ]


def catalog_documents(documents: list[dict[str, Any]], digests: dict[str, dict[str, Any]], derived: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Catalog/package form of the source documents (N4): `containerSha256` is the containing PDF's hash; the derived
    page-content digest and any derived extract are separate fields and never stand in for an original-file hash."""
    out = []
    for d in documents:
        doc = {k: v for k, v in d.items() if k not in ("sha256", "bytes")}
        doc.update({"containerSha256": d["sha256"], "containerBytes": d["bytes"],
                    "workerAccess": "REVIEWER_ONLY" if "BILINGUAL" in d["kind"] else "ALLOWED"})
        if d["documentId"] in digests:
            g = digests[d["documentId"]]
            doc["pageContentDigest"] = {k: g[k] for k in ("algorithm", "version", "role", "isOriginalFileHash", "pages", "sha256")}
        if derived is not None and d["kind"] == "MAIN_LABEL_FILE":
            doc["derivedExtract"] = {"kind": "DERIVED_PAGE_EXTRACT", "documentPath": f"labels/{DERIVED_NAME}", "sha256": derived["sha256"],
                                     "bytes": derived["bytes"], "pageRange": derived["parentPageRange"], "parentContainerSha256": d["sha256"],
                                     "disclosure": DERIVED_DISCLOSURE}
        out.append(doc)
    return out


def load_derived(root: Path) -> tuple[bytes, dict[str, Any]]:
    """The derived pages 1-40 extract written by scripts/build_derived_extract.py, re-verified against the parent PDF."""
    from ev_pipeline.release.derived_extract import page_hashes

    folder = root / DERIVED_DIR
    meta = _read_json(folder / "metadata.json")
    data = (folder / DERIVED_NAME).read_bytes()
    parent = root / "benchmark" / "g1" / "corpus" / "pdfs" / f"{PARAQUAT_ID}.pdf"
    if (sha256_bytes(data) != meta["sha256"] or len(data) != meta["bytes"] or meta["parentContainerSha256"] != PARAQUAT_SHA
            or sha256_bytes(parent.read_bytes()) != PARAQUAT_SHA or meta["parentPageRange"] != [1, 40] or meta["pageCount"] != 40
            or page_hashes(data, range(1, 41)) != page_hashes(parent, range(1, 41))):
        raise EvidenceError("derived main-label extract failed verification; the composite PDF is never substituted")
    return data, meta


def load_relationships(root: Path, product_id: str) -> list[dict[str, Any]]:
    doc = _read_json(root / RELATIONSHIPS)
    if doc["integritySha256"] != sha256_text(portable_canonical({k: v for k, v in doc.items() if k != "integritySha256"})):
        raise EvidenceError("registration relationships failed their integrity hash")
    if doc["audit"] != {"unexplainedAliases": {}, "collisions": {}}:
        raise EvidenceError("registration relationships report unexplained aliases or collisions")
    return list(doc["relationships"].get(product_id, []))


def _section(row: dict[str, str]) -> str:
    page, row_no = int(row["page"]), int(row["row"])
    if page in (46, 47) or (page == 48 and row_no <= 4):
        return "PPE"
    if page >= 48 and row_no >= 5 or page == 49:
        return "FIRST_AID"
    return "PRECAUTIONARY"


def reviewer_import(evidence: dict[str, Any]) -> dict[str, Any]:
    metadata = evidence["paraquatMetadata"]
    supplement_id = f"{PARAQUAT_ID}-supplement-2018-08-31"
    candidates = []
    for row in evidence["pairs"]:
        candidates.append({
            "schemaVersion": "1.0.0", "pairId": row["pairId"], "productId": "87290-35", "labelFileId": PARAQUAT_ID,
            "sourceDocumentId": supplement_id, "page": int(row["page"]), "table": int(row["table"]), "row": int(row["row"]),
            "section": _section(row), "enTextVerbatim": row["enTextVerbatim"], "esTextVerbatim": row["esTextVerbatim"],
            "enSha256": sha256_text(row["enTextVerbatim"]), "esSha256": sha256_text(row["esTextVerbatim"]),
            "unmappedGlyphs": row["unmappedGlyphs"].casefold() == "true", "proposedBy": row["proposedBy"],
            "status": "HUMAN_REVIEW_REQUIRED", "firstReview": None, "independentReview": None, "disagreement": None,
            "adjudication": None, "workerDisplayEligible": False,
        })
    body = {
        "schemaVersion": "1.0.0", "datasetId": "accepted-source-candidates-2026-11-27", "builtAt": BUILT_AT,
        "sourcePacket": "reports/release/source-candidates/087290-00035-20220824", "sourceCsvSha256": sha256_bytes(
            (Path(evidence["paraquatPdf"]).parents[4] / "reports" / "release" / "source-candidates" / PARAQUAT_ID / "row-candidates.csv").read_bytes()),
        "product": {"productId": "87290-35", "name": metadata["productName"], "registrant": metadata["registrant"]},
        "documents": source_documents(metadata), "candidates": candidates,
        "notice": "Restricted reviewer data. Every association requires independent authorized human review; none is worker-display eligible.",
    }
    body["integritySha256"] = sha256_text(portable_canonical({k: v for k, v in body.items() if k != "integritySha256"}))
    return body


def _gate(root: Path) -> dict[str, Any]:
    path = root / "benchmark" / "g1" / "results" / "g1-results.json"
    raw = path.read_bytes()
    doc = json.loads(raw)
    return {"guideMatching": {"decision": doc["decision"], "resultSha256": sha256_bytes(raw), "runId": doc.get("runId"),
                               "corpusManifestSha256": doc.get("corpusManifestSha256")}}


def _write(path: Path, text: str) -> None:
    """LF line endings on every OS, so file bytes, the catalog `bytes` field and hashes do not depend on the build machine."""
    path.write_text(text, encoding="utf-8", newline="\n")


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    if path.read_bytes() != data:
        raise EvidenceError(f"{path}: written bytes do not verify")


def _paraquat_package(root: Path, evidence: dict[str, Any], document_path: str) -> dict[str, Any]:
    from ev_pipeline.evidence.build import manifest_problems, worker_evidence, worker_evidence_problems

    manifest = _read_json(root / EVIDENCE_DIR / "evidence.json")
    problems = manifest_problems(manifest, Path(evidence["paraquatPdf"]), root / EVIDENCE_DIR)
    if problems:
        raise EvidenceError("statement evidence failed verification: " + "; ".join(problems[:5]))
    occurrences = {o["pairId"]: o for o in manifest["occurrences"]}
    derived_bytes, derived = load_derived(root)
    records: list[TranslationRecord] = []
    for row in evidence["pairs"]:
        pair_id = row["pairId"]
        page = int(row["page"])
        cell = occurrences[pair_id]["english"]
        if cell["bboxStatus"] != "OK":
            raise EvidenceError(f"{pair_id}: no statement-level English box")
        prov = Provenance(PARAQUAT_ID, PARAQUAT_SHA, pair_id, page, tuple(float(v) for v in cell["bbox"]))  # type: ignore[arg-type]
        records.append(TranslationRecord(pair_id, _section(row), None, row["enTextVerbatim"], "PENDING_REVIEW", prov,
                                         reasons=["English-Spanish association from the accepted evidence packet requires independent human review"],
                                         candidate={"origin": "OFFICIAL_LABEL_PACKET", "pairId": pair_id, "reviewStatus": "HUMAN_REVIEW_REQUIRED"}))
    metadata = evidence["paraquatMetadata"]
    product = {
        "productId": "87290-35", "name": metadata["productName"], "registrant": metadata["registrant"], "aliases": ["87290-35"],
        "status": "Active", "restrictedUse": True, "signalWord": "DANGER", "decisionNumber": "578845",
        "dataMode": "PREBUILT_STATIC", "lastRefreshedAt": "2026-11-26",
        "sourceDocuments": catalog_documents(source_documents(metadata), {d["documentId"]: d["pageContentDigest"] for d in manifest["documents"]}, derived),
        "relationships": load_relationships(root, "87290-35"),
    }
    label = {
        "labelFileId": PARAQUAT_ID, "sha256": PARAQUAT_SHA, "url": metadata["sourceUrl"], "acceptedDate": "2022-08-24",
        "pages": 49, "complete": True, "unreadablePages": [], "versions": [PARAQUAT_ID], "documentPath": document_path,
        "documentSha256": derived["sha256"], "documentBytes": len(derived_bytes), "documentKind": "DERIVED_PAGE_EXTRACT",
        "documentParentSha256": PARAQUAT_SHA, "documentPageRange": derived["parentPageRange"], "documentDisclosure": DERIVED_DISCLOSURE,
    }
    pkg = build_package(product=product, label=label, records=records, built_at=BUILT_AT,
                        guide={"edition": "STGPL-2e-2024-12", "verifiedEntries": 0}, capability_gates=_gate(root), synthetic=False)
    for statement in pkg["statements"]:  # English crop evidence only; no Spanish crop, no bilingual full page (N2 restriction)
        statement["evidence"] = worker_evidence(occurrences[statement["id"]], f"evidence/{PARAQUAT_ID}", page_image_allowed=False)
    pkg["contentHash"] = content_hash(pkg)
    leaks = worker_evidence_problems(pkg["statements"], manifest)
    if leaks:
        raise EvidenceError("worker evidence would expose reviewer-only material: " + "; ".join(leaks[:5]))
    problems = validate_package(pkg, [], current_g1_decision="INCOMPLETE", current_g1_sha256=_gate(root)["guideMatching"]["resultSha256"])
    if problems:
        raise EvidenceError("Paraquat package rejected: " + "; ".join(str(p) for p in problems))
    return pkg


def _lannate_package(root: Path, evidence: dict[str, Any], document_path: str) -> dict[str, Any]:
    metadata = evidence["lannateMetadata"]
    label = {
        "labelFileId": LANNATE_ID, "sha256": LANNATE_SHA, "url": metadata["sourceUrl"], "acceptedDate": "2025-07-29",
        "pages": 33, "complete": False, "unreadablePages": metadata["textLayer"]["ocrRequiredPages"], "versions": [LANNATE_ID],
        "documentPath": document_path, "documentSha256": LANNATE_SHA, "documentBytes": 1_457_894,
    }
    product = {
        "productId": "61842-55", "name": metadata["productName"], "registrant": metadata["registrant"], "aliases": ["61842-55", "352-384"],
        "status": "Active", "restrictedUse": True, "signalWord": "DANGER", "dataMode": "PREBUILT_STATIC", "lastRefreshedAt": "2026-11-27",
        "extractionStatus": "OCR_OR_PAGE_IMAGE_REVIEW_REQUIRED", "sourceDocuments": catalog_documents([{
            "schemaVersion": "1.0.0", "documentId": f"{LANNATE_ID}-main-2025-07-29", "kind": "MAIN_LABEL_FILE", "labelFileId": LANNATE_ID,
            "productId": "61842-55", "documentDate": "2025-07-29", "pageRange": [1, 33], "sourceUrl": metadata["sourceUrl"],
            "sha256": LANNATE_SHA, "bytes": 1_457_894, "extractionState": "OCR_REQUIRED",
            "provenanceNote": ("Genuine EPA PPLS PDF. Pages 3-33 have no usable text layer and need OCR or page-image review. Unreadable "
                               "text is not evidence that the document contains no Spanish; no Spanish safety associations are imported.")
        }], {}, None),
        "relationships": load_relationships(root, "61842-55"),
    }
    pkg = build_package(product=product, label=label, records=[], built_at=BUILT_AT,
                        guide={"edition": "STGPL-2e-2024-12", "verifiedEntries": 0}, capability_gates=_gate(root), synthetic=False)
    problems = validate_package(pkg, [], current_g1_decision="INCOMPLETE", current_g1_sha256=_gate(root)["guideMatching"]["resultSha256"])
    if problems:
        raise EvidenceError("Lannate package rejected: " + "; ".join(str(p) for p in problems))
    return pkg


def build(root: Path, public_data: Path, *, review_dir: Path) -> dict[str, Any]:
    """Read the evidence under `root`; write the worker catalog to `public_data` and the restricted reviewer import to `review_dir`.

    Both output locations are chosen by the caller and nothing else is written, so tests can build into a temporary directory
    without touching app/public/data or data/review-candidates. `root` is only read.
    """
    evidence = verify_packet(root)
    labels_dir, packages_dir = public_data / "labels", public_data / "packages"
    labels_dir.mkdir(parents=True, exist_ok=True)
    packages_dir.mkdir(parents=True, exist_ok=True)
    derived_bytes, _derived = load_derived(root)  # the composite PDF is never published to workers (N2/N4)
    _write_bytes(labels_dir / DERIVED_NAME, derived_bytes)
    shutil.copyfile(evidence["lannatePdf"], labels_dir / f"{LANNATE_ID}.pdf")
    paraquat = _paraquat_package(root, evidence, f"labels/{DERIVED_NAME}")
    for statement in paraquat["statements"]:  # publish exactly the English crops the package references, re-verified
        ev = statement["evidence"]
        if ev["cropPath"] is not None:
            source = root / EVIDENCE_DIR / ev["cropPath"].removeprefix(f"evidence/{PARAQUAT_ID}/")
            data = source.read_bytes()
            if sha256_bytes(data) != ev["cropSha256"] or "/crops/en/" not in ev["cropPath"]:
                raise EvidenceError(f"{statement['id']}: English crop failed verification")
            _write_bytes(public_data / ev["cropPath"], data)
    lannate = _lannate_package(root, evidence, f"labels/{LANNATE_ID}.pdf")
    package_docs = [(paraquat, evidence["paraquatMetadata"]), (lannate, evidence["lannateMetadata"])]
    products = []
    for pkg, _metadata in package_docs:
        label_id = pkg["label"]["labelFileId"]
        out = packages_dir / label_id
        out.mkdir(parents=True, exist_ok=True)
        text = pretty_json(pkg)
        path = f"packages/{label_id}/{pkg['contentHash']}.json"
        _write(public_data / path, text)
        products.append({**pkg["product"], "labels": [{"labelFileId": label_id, "acceptedDate": pkg["label"]["acceptedDate"],
            "contentHash": pkg["contentHash"], "path": path, "bytes": len(text.encode("utf-8")), "documentPath": pkg["label"]["documentPath"],
            "documentSha256": pkg["label"]["documentSha256"], "documentBytes": pkg["label"]["documentBytes"], "synthetic": False,
            "complete": pkg["label"]["complete"], "coverage": pkg["coverage"], "publishedAt": BUILT_AT}]})
    index = {"schemaVersion": "1.0.0", "generatedAt": BUILT_AT, "synthetic": False, "catalogMode": "PREBUILT_STATIC",
             "lastRefreshedAt": "2026-11-27", "livePplsStatus": "OPTIONAL_UNAVAILABLE_AT_BUILD", "products": products}
    index["indexHash"] = sha256_text(portable_canonical({k: v for k, v in index.items() if k not in ("indexHash", "generatedAt")}))
    _write(public_data / "index.json", pretty_json(index))
    review_dir.mkdir(parents=True, exist_ok=True)
    review = reviewer_import(evidence)
    target = review_dir / f"{PARAQUAT_ID}.json"
    if not (target.exists() and json.loads(target.read_text(encoding="utf-8")) == review):  # identical content: leave the file untouched
        _write(target, pretty_json(review))
    return {"schemaVersion": "1.0.0", "products": 2, "paraquatPairs": 35, "paraquatPdfSha256": PARAQUAT_SHA,
            "lannatePdfSha256": LANNATE_SHA, "catalogHash": index["indexHash"], "reviewImportHash": review["integritySha256"]}
