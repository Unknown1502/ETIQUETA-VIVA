"""Regenerate the SYNTHETIC fixtures that the Node tests and the browser check use. Deterministic: fixed clock, no network.

  python scripts/make_app_fixtures.py

Writes app/tests/fixtures/{canonical-vectors.json, index.json, packages/<label>/<hash>.json, package.synthetic.json}.
Everything produced here is flagged synthetic; the Spanish strings are placeholders, not product content.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "tests")]

from test_translate_gate import GUIDE, PROV, exact, human, official, package, pending, unavailable  # noqa: E402

from ev_pipeline.translate.package import validate_package  # noqa: E402
from ev_pipeline.util import portable_canonical, pretty_json, sha256_text  # noqa: E402

OUT = ROOT / "app" / "tests" / "fixtures"


_SYN_PROV = {"source": "SYNTHETIC", "recordPath": "synthetic/ppls.json", "recordSha256": "e" * 64}
# SYNTHETIC typed relationships (N3) for the synthetic product: one transfer and one brand. Not real registration data.
SYNTHETIC_RELATIONSHIPS = [
    {"type": "TRANSFER", "fromRegNo": "352-384", "toRegNo": "61842-55", "transferDate": "2023-01-12", "transferDateStatus": "SOURCE_PROVIDED",
     "previousCompany": "SYNTHETIC PREVIOUS CO", "provenance": {**_SYN_PROV, "field": "transfer_history"}},
    {"type": "ALTERNATE_BRAND", "name": "SYNTHETIC BRAND LV", "regNo": "61842-55", "brandStatus": "ACTIVE", "provenance": {**_SYN_PROV, "field": "altbrandnames"}},
]


def _png(size: tuple[int, int], ink: tuple[int, int, int, int]) -> bytes:
    """A deterministic SYNTHETIC evidence image: a frame and one dark bar. No text, nothing from a real label."""
    import io

    from PIL import Image, ImageDraw

    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((1, 1, size[0] - 2, size[1] - 2), outline="black")
    draw.rectangle(ink, fill="black")
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=False)
    return buf.getvalue()

VECTORS = [
    {"doc": {"b": 1, "a": [1, 2.5, 72.0, None, True, "x"]}},
    {"doc": {"bbox": [72.0, 80.5, 400.0, 92.25], "pct": 20.0, "n": 0, "neg": -3}},
    {"doc": {"text": "caf\u00e9 \u00f1 \u2265 14 \"quoted\" back\\slash\nnewline\ttab", "emoji": "\U0001f600"}},
    {"doc": {"nested": {"z": {}, "y": [], "x": [[1], [2, [3]]]}}},
    {"doc": {}},
    {"doc": {"k\u00e9y": 1, "a": 2}},
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for generated in (OUT / "packages", OUT / "labels", OUT / "evidence"):
        if generated.exists():
            shutil.rmtree(generated)
    for v in VECTORS:
        v["canonical"] = portable_canonical(v["doc"])
        v["sha256"] = sha256_text(v["canonical"])
    (OUT / "canonical-vectors.json").write_text(pretty_json(VECTORS), encoding="utf-8")

    from ev_pipeline.ppls.identity import normalize_regno

    inputs = ["352-384", " 352 \u2013 384 ", "000352-00384", "352\u2011384", "352.384", "352 384", "100-1295-AA", "432-1234-5678", "352384", "", "   ", "abc",
              "352-", "-384", "352-384-1-2", "1234567-1", "1-123456", "352-38x", "CA-190001", "ca 190001", "\u00b2-3", "61842-55", "061842-00055"]
    ident = [{"input": s, "status": (n := normalize_regno(s)).status, "value": n.value} for s in inputs]
    (OUT / "identity-vectors.json").write_text(pretty_json(ident), encoding="utf-8")

    recs = [exact(1), human(2), official(3), unavailable(4), pending(5)]
    pkg = package(recs)
    document = b"%PDF-1.4\n% SYNTHETIC OFFLINE DOCUMENT - NOT A PESTICIDE LABEL\n%%EOF\n"
    document_sha = sha256_text(document.decode("ascii"))
    pkg["label"].update({"sha256": document_sha, "documentPath": f"labels/{PROV.label_file_id}.pdf",
                         "documentSha256": document_sha, "documentBytes": len(document)})
    for statement in pkg["statements"]:
        if statement["status"] == "VERIFIED_OFFICIAL_LABEL":
            statement["source"].update({"labelSha256": document_sha, "documentSha256": document_sha, "documentBytes": len(document)})
    # SYNTHETIC statement-level evidence (N2): one statement with an OK box and crop, one with bboxStatus=UNAVAILABLE.
    label_id = pkg["label"]["labelFileId"]
    doc_id = f"{label_id}-synthetic-main"
    pkg["product"]["sourceDocuments"] = [{
        "schemaVersion": "1.0.0", "documentId": doc_id, "kind": "MAIN_LABEL_FILE", "labelFileId": label_id, "productId": "61842-55",
        "documentDate": "2025-07-29", "pageRange": [1, 2], "sourceUrl": "https://example.invalid/x.pdf", "containerSha256": document_sha,
        "containerBytes": len(document), "workerAccess": "ALLOWED", "provenanceNote": "SYNTHETIC test document."}]
    images = {"pages/page-01.png": _png((306, 396), (36, 40, 200, 46)), "crops/en/L-p1-s1.png": _png((170, 14), (4, 4, 160, 10))}
    base = f"evidence/{label_id}"
    common = {"lang": "en", "documentId": doc_id, "containerSha256": document_sha, "pageNumber": 1, "pdfPageIndex": 0, "printedPage": None,
              "pageSize": [612.0, 792.0], "pageImagePath": f"{base}/pages/page-01.png", "pageImageSha256": hashlib.sha256(images["pages/page-01.png"]).hexdigest()}
    by_status = {s["status"]: s for s in pkg["statements"]}
    by_status["VERIFIED_GUIDE_EXACT"]["evidence"] = {**common, "bboxStatus": "OK", "method": "PDFPLUMBER_WORD_UNION", "reason": None,
                                                     "bbox": list(PROV.bbox), "cropPath": f"{base}/crops/en/L-p1-s1.png",
                                                     "cropSha256": hashlib.sha256(images["crops/en/L-p1-s1.png"]).hexdigest()}
    by_status["UNAVAILABLE"]["evidence"] = {**common, "bboxStatus": "UNAVAILABLE", "method": "PDFPLUMBER_TABLE_CELL", "reason": "CELL_TEXT_MISMATCH",
                                            "bbox": None, "cropPath": None, "cropSha256": None}
    for rel, data in images.items():
        (OUT / base / rel).parent.mkdir(parents=True, exist_ok=True)
        (OUT / base / rel).write_bytes(data)
    import copy

    from ev_pipeline.translate.package import content_hash, worker_may_open_label_document

    (OUT / "labels").mkdir(parents=True, exist_ok=True)
    (OUT / f"labels/{label_id}.pdf").write_bytes(document)

    def publish(p: dict[str, Any], package_name: str, index_name: str) -> str:
        p["contentHash"] = content_hash(p)
        assert validate_package(p, GUIDE) == [], validate_package(p, GUIDE)
        path = f"packages/{label_id}/{p['contentHash']}.json"
        (OUT / "packages" / label_id).mkdir(parents=True, exist_ok=True)
        text = pretty_json(p)
        (OUT / path).write_text(text, encoding="utf-8")
        (OUT / package_name).write_text(text, encoding="utf-8")
        idx = {
            "schemaVersion": "1.0.0", "generatedAt": "2026-01-01T00:00:00+00:00", "synthetic": True,
            "products": [{"productId": "61842-55", "name": "SYNTHETIC PRODUCT", "registrant": "SYNTHETIC CO", "aliases": ["61842-55", "352-384"],
                          "sourceDocuments": p["product"]["sourceDocuments"], "relationships": SYNTHETIC_RELATIONSHIPS,
                          "labels": [{"labelFileId": label_id, "acceptedDate": "2025-07-29", "contentHash": p["contentHash"], "path": path,
                                      "bytes": len(text.encode("utf-8")), "documentPath": p["label"]["documentPath"],
                                      "documentSha256": p["label"]["documentSha256"], "documentBytes": p["label"]["documentBytes"], "synthetic": True,
                                      "complete": True, "coverage": p["coverage"], "publishedAt": "2026-01-01T00:00:00+00:00"}]}],
        }
        idx["indexHash"] = sha256_text(portable_canonical({k: v for k, v in idx.items() if k not in ("indexHash", "generatedAt")}))
        (OUT / index_name).write_text(pretty_json(idx), encoding="utf-8")
        return str(p["contentHash"])

    main_hash = publish(pkg, "package.synthetic.json", "index.json")
    assert worker_may_open_label_document(pkg)
    # SYNTHETIC bilingual variant (N4 shape): the container PDF also holds a bilingual supplement whose Spanish is pending human
    # review. The container is never the offline document; the worker document is a SYNTHETIC derived page-range extract of the
    # main pages only (a different file with its own hash). Supplement evidence is the English crop only (no full-page image).
    bilingual = copy.deepcopy(pkg)
    extract = b"%PDF-1.4\n% SYNTHETIC DERIVED PAGE EXTRACT (page 2 of the container) - NOT A PESTICIDE LABEL\n%%EOF\n"
    extract_sha = sha256_text(extract.decode("ascii"))
    extract_path = f"labels/{label_id}-main-p02-02.pdf"
    disclosure = "SYNTHETIC derived extract, page 2 of the container PDF. Not an independently published file."
    (OUT / extract_path).write_bytes(extract)
    bilingual["label"].update({"documentPath": extract_path, "documentSha256": extract_sha, "documentBytes": len(extract),
                               "documentKind": "DERIVED_PAGE_EXTRACT", "documentParentSha256": document_sha, "documentPageRange": [2, 2],
                               "documentDisclosure": disclosure})
    bilingual["product"]["sourceDocuments"] = [
        {**pkg["product"]["sourceDocuments"][0], "documentId": f"{label_id}-synthetic-main", "kind": "MAIN_LABEL_FILE", "pageRange": [2, 2],
         "derivedExtract": {"kind": "DERIVED_PAGE_EXTRACT", "documentPath": extract_path, "sha256": extract_sha, "bytes": len(extract),
                            "pageRange": [2, 2], "parentContainerSha256": document_sha, "disclosure": disclosure}},
        {**pkg["product"]["sourceDocuments"][0], "documentId": f"{label_id}-synthetic-supplement", "kind": "BILINGUAL_SUPPLEMENTAL_MATERIAL",
         "documentDate": "2018-08-31", "approvalNotationDate": "2018-11-14", "pageRange": [1, 1], "workerAccess": "REVIEWER_ONLY",
         "containedInDocumentId": f"{label_id}-synthetic-main"},
    ]
    for statement in bilingual["statements"]:
        if "evidence" in statement:
            statement["evidence"].update({"documentId": f"{label_id}-synthetic-supplement", "pageImagePath": None, "pageImageSha256": None})
    bilingual_hash = publish(bilingual, "package.bilingual.synthetic.json", "index.bilingual.json")
    assert worker_may_open_label_document(bilingual)  # the derived extract, never the container
    composite = copy.deepcopy(bilingual)  # the container as offline document must be rejected (COMPOSITE_DOCUMENT)
    for key in ("documentKind", "documentParentSha256", "documentPageRange", "documentDisclosure"):
        del composite["label"][key]
    composite["label"].update({"documentPath": f"labels/{label_id}.pdf", "documentSha256": document_sha, "documentBytes": len(document)})
    composite["contentHash"] = content_hash(composite)
    assert "COMPOSITE_DOCUMENT" in {p.code for p in validate_package(composite, GUIDE)}
    sys.stdout.write(f"fixtures written: package {main_hash[:12]} bilingual {bilingual_hash[:12]} label {PROV.label_file_id}\n")


if __name__ == "__main__":
    main()
