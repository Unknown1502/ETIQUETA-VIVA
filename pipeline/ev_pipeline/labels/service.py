"""Product and label retrieval with explicit states (docs/08 §3-6, FR-001..FR-006, SAFE-004).

Every outcome is a named state. A failure never degrades to an empty-but-successful result, and nothing is selected silently:
`lookup` returns a `Resolution` that the human must confirm, and `fetch_label` returns the exact label file id, URL and SHA-256.
Every EPA response and PDF is stored in the immutable snapshot store before it is used.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from ev_pipeline.labels.download import DownloadedLabel, download_label, label_url
from ev_pipeline.pdf.textlayer import NotAPdf, TextLayerReport, text_layer_report
from ev_pipeline.ppls.client import PPLS_BASE, EpaSession, FetchError
from ev_pipeline.ppls.identity import Resolution, normalize_regno, resolve
from ev_pipeline.ppls.schema import LabelFile, Product, SchemaDriftError, validate_response
from ev_pipeline.snapshot.store import SnapshotCorrupt, SnapshotError, SnapshotRef, SnapshotStore

LookupState = Literal["OK", "NOT_FOUND", "INVALID", "SLN_UNSUPPORTED", "SCHEMA_DRIFT", "SOURCE_UNAVAILABLE", "STALE_CACHE"]
LabelState = Literal["OK", "NO_LABEL_FILES", "LABEL_UNAVAILABLE", "NOT_A_PDF", "NO_TEXT_LAYER", "PARTIAL_TEXT_LAYER", "INTEGRITY_FAILED"]
Staleness = Literal["CURRENT", "STALE", "UNKNOWN_VERSION"]


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass
class ProductLookup:
    query: str
    state: LookupState
    detail: str = ""
    resolution: Resolution | None = None
    products: list[Product] = field(default_factory=list)
    snapshot: SnapshotRef | None = None
    from_cache: bool = False


@dataclass
class LabelFetch:
    product_id: str
    state: LabelState
    detail: str = ""
    label: LabelFile | None = None
    versions: list[LabelFile] = field(default_factory=list)  # newest first, so a human can choose another version
    url: str = ""
    sha256: str = ""
    snapshot: SnapshotRef | None = None
    data: bytes | None = None
    text_layer: TextLayerReport | None = None
    from_cache: bool = False

    @property
    def usable(self) -> bool:
        """True when the bytes may go to extraction. PARTIAL_TEXT_LAYER is usable but its OCR-needed pages must be reported."""
        return self.state in ("OK", "PARTIAL_TEXT_LAYER") and self.data is not None


def versions_newest_first(p: Product) -> list[LabelFile]:
    return sorted(p.label_files, key=lambda lf: (lf.accepted_date, lf.label_file_id), reverse=True)


def staleness(known_label_file_id: str, product: Product) -> Staleness:
    """Compare a label version a client holds against EPA's current list. Never treats an unknown id as current."""
    known = next((lf for lf in product.label_files if lf.label_file_id == known_label_file_id), None)
    latest = product.latest_label()
    if known is None or latest is None:
        return "UNKNOWN_VERSION"
    return "CURRENT" if latest.label_file_id == known.label_file_id else "STALE"


class LabelService:
    def __init__(self, session: EpaSession, store: SnapshotStore, now: Callable[[], str] = utc_now,
                 probe: Callable[[bytes], TextLayerReport] = text_layer_report) -> None:
        self._session = session
        self._store = store
        self._now = now
        self._probe = probe

    # ------------------------------------------------------------------ product lookup
    def lookup(self, raw: str) -> ProductLookup:
        n = normalize_regno(raw)
        if n.status != "OK" or n.value is None:
            return ProductLookup(raw, n.status, n.note)
        reg = n.value
        try:
            payload, body = self._session.get_product_json(reg)
        except FetchError as exc:
            return self._from_cache(reg, f"EPA unavailable: {exc.reason}")
        except ValueError as exc:  # the body was not JSON (json.JSONDecodeError is a ValueError)
            return ProductLookup(reg, "SCHEMA_DRIFT", f"response is not JSON: {exc}")
        url = PPLS_BASE + reg
        try:
            products = validate_response(reg, payload)
        except SchemaDriftError as exc:
            self._store.put("ppls-json-rejected", reg, body, source_url=url, fetched_at=self._now(), meta={"error": str(exc)})
            return ProductLookup(reg, "SCHEMA_DRIFT", str(exc))
        snap = self._store.put("ppls-json", reg, body, source_url=url, fetched_at=self._now())
        return self._finish(reg, products, snap, from_cache=False, state="OK")

    def _from_cache(self, reg: str, why: str) -> ProductLookup:
        ref = self._store.latest("ppls-json", reg)
        if ref is None:
            return ProductLookup(reg, "SOURCE_UNAVAILABLE", why)
        try:
            products = validate_response(reg, json.loads(self._store.get(ref)))
        except (SnapshotError, SchemaDriftError, ValueError) as exc:
            return ProductLookup(reg, "SOURCE_UNAVAILABLE", f"{why}; cached copy unusable: {exc}")
        return self._finish(reg, products, ref, from_cache=True, state="STALE_CACHE",
                            detail=f"{why}; showing data fetched {ref.fetched_at}, which may be out of date")

    def _finish(self, reg: str, products: list[Product], snap: SnapshotRef, *, from_cache: bool, state: LookupState,
                detail: str = "") -> ProductLookup:
        if not products:
            msg = "EPA returned no product for this number"
            return ProductLookup(reg, "NOT_FOUND", msg, Resolution(reg, "NOT_FOUND", message=msg), [], snap, from_cache)
        res = resolve(reg, products)
        if res.kind == "NOT_FOUND":
            # EPA answered, but no returned product lists this number as current, previous or label registration.
            # The products stay visible for diagnosis; none becomes a candidate, so none can be selected.
            msg = "EPA returned products that do not list this number; none was selected"
            return ProductLookup(reg, "NOT_FOUND", msg, Resolution(reg, "NOT_FOUND", message=msg), products, snap, from_cache)
        return ProductLookup(reg, state, detail or res.message, res, products, snap, from_cache)

    # ------------------------------------------------------------------ label retrieval
    def fetch_label(self, product: Product, label_file_id: str | None = None) -> LabelFetch:
        """Fetch one label PDF. Default is the latest accepted version; pass a `label_file_id` to choose another (FR-006)."""
        versions = versions_newest_first(product)
        if not versions:
            return LabelFetch(product.product_id, "NO_LABEL_FILES", "EPA lists no label files for this product")
        if label_file_id is None:
            label = versions[0]
        else:
            listed = next((v for v in versions if v.label_file_id == label_file_id), None)
            if listed is None:
                return LabelFetch(product.product_id, "LABEL_UNAVAILABLE", f"{label_file_id} is not a listed version of this product", versions=versions)
            label = listed
        out = LabelFetch(product.product_id, "OK", label=label, versions=versions, url=label_url(label))
        data, ref, cached = self._label_bytes(label, out)
        if data is None:
            return out
        out.data, out.snapshot, out.sha256, out.from_cache = data, ref, ref.sha256 if ref else "", cached
        try:
            rep = self._probe(data)
        except NotAPdf as exc:
            out.state, out.detail = "NOT_A_PDF", str(exc)
            return out
        except Exception as exc:  # unreadable/encrypted/corrupt PDF: say so, never return a silent empty result
            out.state, out.detail = "NOT_A_PDF", f"PDF could not be read: {exc!r}"
            return out
        out.text_layer = rep
        if not rep.has_text_layer:
            out.state, out.detail = "NO_TEXT_LAYER", "no readable text on any page; OCR is required and no Spanish may be produced from it"
        elif not rep.fully_text:
            out.state = "PARTIAL_TEXT_LAYER"
            out.detail = f"pages needing OCR or manual reading: {rep.ocr_required_pages}"
        return out

    def _label_bytes(self, label: LabelFile, out: LabelFetch) -> tuple[bytes | None, SnapshotRef | None, bool]:
        ref = self._store.latest("label-pdf", label.label_file_id)  # a label file id embeds its date, so its bytes are fixed
        if ref is not None:
            try:
                return self._store.get(ref), ref, True
            except SnapshotCorrupt as exc:
                out.state, out.detail = "INTEGRITY_FAILED", f"stored copy failed its hash check: {exc}"
                return None, None, False
            except SnapshotError:
                pass  # blob missing: fall through and re-download
        try:
            dl: DownloadedLabel = download_label(self._session, label)
        except FetchError as exc:
            out.state, out.detail = "LABEL_UNAVAILABLE", f"{exc.status or 'network'}: {exc.reason}"
            return None, None, False
        ref = self._store.put("label-pdf", label.label_file_id, dl.data, source_url=dl.url, fetched_at=self._now(),
                              meta={"contentType": dl.content_type, "acceptedDate": label.accepted_date})
        return dl.data, ref, False
