"""Worker package: build, hash and validate (SAFE-001, SAFE-002, SAFE-007, DATA-006).

`validate_package` is the last gate before publication and the only input it trusts is the package itself plus the verified guide
entries. It re-derives hashes, coverage and quantity checks, so a package edited by hand, built by a buggy builder, or carrying
Spanish under an ineligible status is rejected. Coverage is reported per source and is never summed into one percentage.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import re

from ev_pipeline.evidence.bbox import problem as bbox_problem
from ev_pipeline.match.quantities import compare
from ev_pipeline.translate.records import TranslationRecord, text_sha
from ev_pipeline.translate.status import ALL_STATUSES, ELIGIBLE, SOURCE_OF, spanish_allowed
from ev_pipeline.translate.worker_projection import source_problems, statement_problems
from ev_pipeline.util import portable_canonical, sha256_text

SCHEMA_VERSION = "1.0.0"
FORBIDDEN_KEYS = frozenset({"candidate", "internalNotes", "problems", "reviewerNotes", "es_text", "en_text"})
COVERAGE_KEYS = {
    "guideExact": "VERIFIED_GUIDE_EXACT", "template": "VERIFIED_GUIDE_TEMPLATE", "officialLabelTranslation": "VERIFIED_OFFICIAL_LABEL",
    "humanReviewed": "HUMAN_REVIEWED", "awaitingReview": "PENDING_REVIEW", "ambiguous": "AMBIGUOUS", "untranslated": "UNAVAILABLE",
    "rejected": "REJECTED", "staleVersion": "STALE_VERSION",
}


@dataclass(frozen=True)
class PackageProblem:
    code: str
    where: str
    detail: str

    def __str__(self) -> str:
        return f"{self.code} [{self.where}] {self.detail}"


def coverage(statuses: list[str]) -> dict[str, Any]:
    """Per-source counts. Deliberately has no combined/overall figure: summing sources would present exact-guide matching,
    official translations and human reviews as one number, which hides what each one covers."""
    n = len(statuses)
    out: dict[str, Any] = {"statements": n}
    for key, st in COVERAGE_KEYS.items():
        c = sum(1 for s in statuses if s == st)
        out[key] = {"count": c, "percentOfStatements": round(100 * c / n, 1) if n else None}
    out["note"] = "Counts are per source and are not summed into one percentage."
    return out


def content_hash(pkg: dict[str, Any]) -> str:
    """SHA-256 of the portable canonical form (identical in Python and in the browser, see util.portable_canonical)."""
    return sha256_text(portable_canonical({k: v for k, v in pkg.items() if k != "contentHash"}))


GUIDE_STATUSES = frozenset({"VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE"})


def build_package(*, product: dict[str, Any], label: dict[str, Any], records: list[TranslationRecord], built_at: str,
                  guide: dict[str, Any], capability_gates: dict[str, Any], synthetic: bool = False) -> dict[str, Any]:
    pub = [r.published() for r in records]
    pkg: dict[str, Any] = {
        "schemaVersion": SCHEMA_VERSION, "synthetic": bool(synthetic or any(r.synthetic for r in records)),
        "product": product, "label": label, "guide": guide, "capabilityGates": capability_gates, "builtAt": built_at,
        "statements": pub, "coverage": coverage([p["status"] for p in pub]),
    }
    pkg["contentHash"] = content_hash(pkg)
    return pkg


def _walk_keys(obj: Any, path: str = "$") -> list[tuple[str, str]]:
    found: list[tuple[str, str]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_KEYS:
                found.append((f"{path}.{k}", k))
            found += _walk_keys(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            found += _walk_keys(v, f"{path}[{i}]")
    return found


def validate_package(pkg: dict[str, Any], guide_entries: list[dict[str, Any]] | None = None, *,
                     current_g1_decision: str | None = None, current_g1_sha256: str | None = None) -> list[PackageProblem]:
    P: list[PackageProblem] = []

    def bad(code: str, where: str, detail: str) -> None:
        P.append(PackageProblem(code, where, detail))

    for k in ("schemaVersion", "synthetic", "product", "label", "guide", "capabilityGates", "builtAt", "statements", "coverage", "contentHash"):
        if k not in pkg:
            bad("MISSING_FIELD", "$", k)
    if P:
        return P
    if pkg["schemaVersion"] != SCHEMA_VERSION:
        bad("SCHEMA_VERSION", "$.schemaVersion", f"expected {SCHEMA_VERSION}")
    if pkg["contentHash"] != content_hash(pkg):
        bad("HASH_MISMATCH", "$.contentHash", "the package content does not match its hash (edited after build?)")
    for where, key in _walk_keys(pkg):
        bad("FORBIDDEN_KEY", where, f"'{key}' must never appear in a worker package")
    prod, label = pkg["product"], pkg["label"]
    gates = pkg["capabilityGates"]
    guide_gate = gates.get("guideMatching") if isinstance(gates, dict) else None
    if not isinstance(guide_gate, dict) or guide_gate.get("decision") not in ("PASS", "INCOMPLETE", "NO_GO"):
        bad("CAPABILITY_GATE", "$.capabilityGates.guideMatching", "missing or invalid G1 decision")
        guide_gate = {}
    if current_g1_decision is not None and guide_gate.get("decision") != current_g1_decision:
        bad("CAPABILITY_GATE_EVIDENCE", "$.capabilityGates.guideMatching", "package G1 decision differs from the current result")
    if current_g1_sha256 is not None and guide_gate.get("resultSha256") != current_g1_sha256:
        bad("CAPABILITY_GATE_EVIDENCE", "$.capabilityGates.guideMatching.resultSha256", "package is not bound to the current G1 result")
    effective_guide_decision = current_g1_decision if current_g1_decision is not None else guide_gate.get("decision")
    for k in ("productId", "name"):
        if not prod.get(k):
            bad("PRODUCT_IDENTITY", f"$.product.{k}", "missing")
    for k in ("labelFileId", "sha256", "url", "acceptedDate", "pages", "complete", "unreadablePages", "versions", "documentPath", "documentSha256", "documentBytes"):
        if label.get(k) in (None, ""):
            bad("LABEL_IDENTITY", f"$.label.{k}", "missing")
    if not isinstance(label.get("documentBytes"), int) or label.get("documentBytes", 0) <= 0:
        bad("LABEL_DOCUMENT", "$.label", "offline source document byte length is missing")
    if label.get("documentKind") == "DERIVED_PAGE_EXTRACT":
        rng = label.get("documentPageRange")
        if (label.get("documentParentSha256") != label.get("sha256") or label.get("documentSha256") == label.get("sha256")
                or not (isinstance(rng, list) and len(rng) == 2 and all(isinstance(v, int) for v in rng) and 1 <= rng[0] <= rng[1])
                or not label.get("documentDisclosure")):
            bad("LABEL_DOCUMENT", "$.label", "a derived extract needs its own hash, its parent container hash, its page range and its disclosure")
    elif any(k in label for k in ("documentKind", "documentParentSha256", "documentPageRange", "documentDisclosure")):
        bad("LABEL_DOCUMENT", "$.label", "unknown offline document kind")
    elif label.get("documentSha256") != label.get("sha256"):
        bad("LABEL_DOCUMENT", "$.label", "offline source document hash does not match the package label")
    for j, d in enumerate(prod.get("sourceDocuments") or []):  # fail closed: an unnamed hash cannot be checked against the container rule
        if (not isinstance(d, dict) or "sha256" in d or not _SHA256.match(str(d.get("containerSha256", "")))
                or d.get("workerAccess") not in ("ALLOWED", "REVIEWER_ONLY")):
            bad("SOURCE_DOCUMENT", f"$.product.sourceDocuments[{j}]",
                "needs containerSha256 (the containing PDF's hash; a bare sha256 is ambiguous) and an explicit workerAccess")
    if not worker_may_open_label_document(pkg):
        bad("COMPOSITE_DOCUMENT", "$.label.documentPath", "the offline document is a container PDF that holds a reviewer-only (bilingual) document")
    by_entry = {e["entryId"]: e for e in guide_entries or []}
    seen: set[str] = set()
    any_synth = False
    for i, st in enumerate(pkg["statements"]):
        w = f"$.statements[{i}]"
        sid = st.get("id", "")
        if sid in seen:
            bad("DUPLICATE_ID", w, sid)
        seen.add(sid)
        status, es, en = st.get("status"), st.get("es"), st.get("en")
        any_synth = any_synth or bool(st.get("synthetic"))
        if status not in ALL_STATUSES:
            bad("UNKNOWN_STATUS", w, str(status))
            continue
        if status in GUIDE_STATUSES and effective_guide_decision != "PASS":
            bad("G1_GUIDE_GATE", w, f"{status} cannot reach workers while G1 is {effective_guide_decision!r}")
        if not en or st.get("enSha256") != text_sha(en):
            bad("EN_HASH", w, "English text missing or its hash does not match")
        for detail in statement_problems(st):  # DEC-036: a strict allowlist at every depth; unknown or prohibited keys reject the package
            bad("WORKER_PROJECTION", w, detail)
        if "evidence" in st:
            _check_evidence(st, prod, label, w, bad)
        if not spanish_allowed(status):
            if es is not None or st.get("esSha256") is not None or "source" in st:
                bad("SPANISH_ON_INELIGIBLE", w, f"status {status} must carry no Spanish text, hash or source")
            continue
        if not es or st.get("esSha256") != text_sha(es):
            bad("ES_HASH", w, "Spanish text missing or its hash does not match")
            continue
        src = st.get("source") or {}
        if src.get("kind") != SOURCE_OF[status]:
            bad("SOURCE_KIND", w, f"{status} requires source.kind {SOURCE_OF[status]}")
        for detail in source_problems(src, SOURCE_OF[status]):
            bad("WORKER_SOURCE", w, detail)
        _check_source(status, src, es, prod, label, guide_entries is not None, by_entry, w, bad)
        diffs = compare(en or "", es)
        if diffs:
            bad("QUANTITY_MISMATCH", w, "; ".join(f"{d.kind}: {d.detail}" for d in diffs))
        if not (st.get("page") and st.get("bbox")):
            bad("PROVENANCE", w, "eligible statement without page and bbox")
    if any_synth and not pkg["synthetic"]:
        bad("SYNTHETIC_FLAG", "$.synthetic", "package contains synthetic content but is not flagged synthetic")
    declared = pkg["coverage"]
    if declared != coverage([s.get("status", "") for s in pkg["statements"]]):
        bad("COVERAGE", "$.coverage", "declared coverage does not match the statements")
    if any(k in declared for k in ("overall", "total", "totalPercent", "combined")):
        bad("COVERAGE", "$.coverage", "coverage must not contain a combined figure")
    return P


def _check_source(status: str, src: dict[str, Any], es: str, product: dict[str, Any], label: dict[str, Any], have_guide: bool,
                  by_entry: dict[str, dict[str, Any]], w: str, bad: Any) -> None:
    if status == "VERIFIED_GUIDE_EXACT":
        refs = src.get("entryRefs") or []
        if not refs:
            bad("GUIDE_REF", w, "no guide entry reference")
        elif have_guide:
            e = by_entry.get(refs[0])
            if e is None:
                bad("GUIDE_REF", w, f"unknown guide entry {refs[0]}")
            else:
                if (e.get("verification") or {}).get("status") != "VERIFIED":
                    bad("GUIDE_UNVERIFIED", w, f"guide entry {refs[0]} is not human-verified")
                from ev_pipeline.guide.ingest import hash_side

                if e.get("es") != es or e.get("esSha256") != src.get("esSha256"):
                    bad("GUIDE_TEXT", w, "Spanish text differs from the verified guide entry")
                if hash_side(str(e.get("es", ""))) != e.get("esSha256"):
                    bad("GUIDE_TEXT", w, "the guide entry's Spanish no longer matches the hash recorded when it was extracted (entry altered)")
    elif status == "VERIFIED_OFFICIAL_LABEL":
        if src.get("productId") != product.get("productId"):
            bad("OFFICIAL_IDENTITY", w, "the official Spanish source belongs to a different product")
        if (src.get("labelSha256") != label.get("sha256") or src.get("documentSha256") != label.get("sha256")
                or src.get("labelFileId") != label.get("labelFileId") or src.get("documentId") != label.get("labelFileId")):
            bad("OFFICIAL_IDENTITY", w, "the Spanish text was taken from a different document/version than the package label")
        if src.get("documentVersionDate") != label.get("acceptedDate"):
            bad("OFFICIAL_IDENTITY", w, "the official source version date differs from the package label")
        if not src.get("sourceUrl") or not isinstance(src.get("documentBytes"), int) or src.get("documentBytes", 0) <= 0:
            bad("OFFICIAL_PROVENANCE", w, "official source URL or preserved document byte length is missing")
        if src.get("extractionState") not in ("EXTRACTED", "PARTIAL_TEXT_LAYER", "OCR_REQUIRED", "HUMAN_TRANSCRIBED") or not src.get("extractionMethod"):
            bad("OFFICIAL_PROVENANCE", w, "official document extraction state/method is missing")
        if not src.get("esPage") or not src.get("esBbox") or not src.get("enPage") or not src.get("enBbox"):
            bad("PROVENANCE", w, "official source without both English and Spanish page/span evidence")
    elif status == "HUMAN_REVIEWED":
        pass  # the approval evidence (separation of duties, qualifications, independent review, adjudication) is proven on the INTERNAL record
        #       when the package is built (`internal_provenance_problems`); a worker package carries none of it (DEC-036)
    elif status == "VERIFIED_GUIDE_TEMPLATE":
        bad("TEMPLATE_UNSUPPORTED", w, "no verified templates exist; template output is disabled")


_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _safe_relative_path(value: Any) -> bool:
    return (isinstance(value, str) and bool(value) and not value.startswith(("/", "\\")) and ":" not in value
            and ".." not in value.replace("\\", "/").split("/"))


def _check_evidence(st: dict[str, Any], product: dict[str, Any], label: dict[str, Any], w: str, bad: Any) -> None:
    """Statement-level source evidence (N2): English-only, bound to one of the product's source documents, never a full-page box."""
    ev = st.get("evidence")
    if not isinstance(ev, dict):
        bad("EVIDENCE", w, "evidence must be an object")
        return
    if ev.get("lang") != "en" or "/crops/es/" in str(ev.get("cropPath")):
        bad("EVIDENCE_LANGUAGE", w, "worker evidence shows the English source only; Spanish crops are restricted reviewer evidence")
    docs = {d.get("documentId"): d for d in product.get("sourceDocuments") or [] if isinstance(d, dict)}
    doc, page = docs.get(ev.get("documentId")), ev.get("pageNumber")
    if doc is None:
        bad("EVIDENCE_DOCUMENT", w, "evidence does not name one of the product's source documents")
    else:
        first, last = (doc.get("pageRange") or [0, -1])[:2]
        if not isinstance(page, int) or not first <= page <= last:
            bad("EVIDENCE_DOCUMENT", w, "evidence page is outside its source document's page range")
        # `containerSha256`: SHA-256 of the container PDF that holds the document's page range (never an original-file hash).
        if ev.get("containerSha256") != doc.get("containerSha256") or doc.get("containerSha256") != label.get("sha256"):
            bad("EVIDENCE_DOCUMENT", w, "evidence container hash differs from its source document's container or the package label file")
        if reviewer_only_document(doc) and (ev.get("pageImagePath") is not None or ev.get("pageImageSha256") is not None):
            bad("EVIDENCE_REVIEWER_ONLY_PAGE", w, "a full-page image of a bilingual/reviewer-only document must not reach workers")
    if page != st.get("page") or not isinstance(page, int) or ev.get("pdfPageIndex") != page - 1:
        bad("EVIDENCE_PAGE", w, "evidence page/index does not match the statement page")
    raw_size = ev.get("pageSize")
    size: list[Any]
    if isinstance(raw_size, list) and len(raw_size) == 2 and all(isinstance(v, (int, float)) and v > 0 for v in raw_size):
        size = raw_size
    else:
        bad("EVIDENCE_PAGE", w, "page size missing")
        size = [0.0, 0.0]
    if ev.get("bboxStatus") == "OK":
        box = ev.get("bbox")
        why: str | None
        if isinstance(box, list) and len(box) == 4 and all(isinstance(v, (int, float)) for v in box):
            why = bbox_problem((float(box[0]), float(box[1]), float(box[2]), float(box[3])), float(size[0]), float(size[1]))
        else:
            why = "NO_BOX"
        if why is not None:
            bad("EVIDENCE_BBOX", w, f"statement box rejected: {why}")
        if not _safe_relative_path(ev.get("cropPath")) or not _SHA256.match(str(ev.get("cropSha256"))):
            bad("EVIDENCE_CROP", w, "an OK box needs a crop path and the crop's SHA-256")
    elif ev.get("bboxStatus") == "UNAVAILABLE":
        if any(ev.get(k) is not None for k in ("bbox", "cropPath", "cropSha256")):
            bad("EVIDENCE_FALLBACK", w, "UNAVAILABLE evidence must carry no box and no crop (no full-page substitute)")
        if not ev.get("reason"):
            bad("EVIDENCE_FALLBACK", w, "UNAVAILABLE evidence needs a reason")
    else:
        bad("EVIDENCE_STATUS", w, "bboxStatus must be OK or UNAVAILABLE")
    page_image = (ev.get("pageImagePath"), ev.get("pageImageSha256"))
    if page_image != (None, None) and (not _safe_relative_path(page_image[0]) or not _SHA256.match(str(page_image[1]))):
        bad("EVIDENCE_PAGE_IMAGE", w, "a full-page context image needs a safe relative path and its SHA-256 (or neither)")


def reviewer_only_document(document: dict[str, Any]) -> bool:
    """Bilingual source documents hold Spanish awaiting human review: reviewer-only (no page image, no file access for workers)."""
    return document.get("workerAccess") == "REVIEWER_ONLY" or "BILINGUAL" in str(document.get("kind", ""))


def worker_may_open_label_document(pkg: dict[str, Any]) -> bool:
    """Whether the worker view may offer the package's label file. Not when that container PDF also holds a reviewer-only document."""
    document = pkg["label"].get("documentSha256") or pkg["label"].get("sha256")
    return not any(reviewer_only_document(d) and d.get("containerSha256") == document for d in pkg["product"].get("sourceDocuments") or [])


def assert_valid(pkg: dict[str, Any], guide_entries: list[dict[str, Any]] | None = None, *,
                 current_g1_decision: str | None = None, current_g1_sha256: str | None = None) -> None:
    problems = validate_package(pkg, guide_entries, current_g1_decision=current_g1_decision, current_g1_sha256=current_g1_sha256)
    if problems:
        raise ValueError("package rejected:\n" + "\n".join(str(p) for p in problems))


ELIGIBLE_STATUSES = ELIGIBLE
