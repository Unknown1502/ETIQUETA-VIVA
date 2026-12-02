"""Product lookup and label retrieval states (FR-001..FR-006, SAFE-004, DATA-001..005, DATA-009).

EPA transport is mocked. The PPLS payload is the real recorded response (fixtures/ppls_352-384.json); label PDFs are SYNTHETIC.
"""

from __future__ import annotations

import copy
import json
import os
import stat
from pathlib import Path

import httpx
import pytest
from pdfgen import TEXT_PAGE, make_pdf

from ev_pipeline.labels.service import LabelService, staleness, versions_newest_first
from ev_pipeline.ppls.client import LABEL_BASE, PPLS_BASE, EpaSession
from ev_pipeline.ppls.schema import validate_response
from ev_pipeline.snapshot.store import SnapshotStore
from ev_pipeline.util import sha256_bytes

FIX = Path(__file__).parent / "fixtures"
RAW = (FIX / "ppls_352-384.json").read_bytes()
PAYLOAD = json.loads(RAW)
PRODUCT = validate_response("352-384", PAYLOAD)[0]
LATEST = PRODUCT.latest_label()
assert LATEST is not None
NOW = "2026-01-01T00:00:00+00:00"


class Net:
    """Scripted EPA. `calls` records every request URL so tests can prove what was (not) fetched."""

    def __init__(self, ppls: bytes | int = RAW, pdf: bytes | int = b"", ctype: str = "application/pdf") -> None:
        self.ppls, self.pdf, self.ctype, self.calls = ppls, pdf, ctype, []

    def __call__(self, req: httpx.Request) -> httpx.Response:
        url = str(req.url)
        self.calls.append(url)
        if url.startswith(PPLS_BASE):
            return httpx.Response(self.ppls, content=b"") if isinstance(self.ppls, int) else httpx.Response(200, content=self.ppls)
        if url.startswith(LABEL_BASE):
            if isinstance(self.pdf, int):
                return httpx.Response(self.pdf)
            return httpx.Response(200, content=self.pdf, headers={"content-type": self.ctype})
        return httpx.Response(500)


def service(net: Net, tmp_path: Path, **kw) -> tuple[LabelService, SnapshotStore]:
    store = SnapshotStore(tmp_path / "snap")
    sess = EpaSession(transport=httpx.MockTransport(net), sleep=lambda s: None, clock=lambda: 0.0)
    return LabelService(sess, store, now=lambda: NOW, **kw), store


# ------------------------------------------------------------------ lookup
def test_lookup_of_a_transferred_number_snapshots_the_exact_response_and_requires_confirmation(tmp_path: Path) -> None:
    net = Net()
    svc, store = service(net, tmp_path)
    r = svc.lookup(" 000352-00384 ")
    assert r.state == "OK" and r.resolution is not None
    assert r.resolution.kind == "PREVIOUS_TRANSFER" and r.resolution.preselected is None and r.resolution.requires_confirmation
    assert [p.product_id for p in r.products] == ["61842-55"]
    assert net.calls == [PPLS_BASE + "352-384"]  # the normalized number is what is sent
    assert r.snapshot is not None and r.snapshot.sha256 == sha256_bytes(RAW) and r.snapshot.source_url == PPLS_BASE + "352-384"
    assert store.get(r.snapshot) == RAW


@pytest.mark.parametrize(("raw", "state"), [("352384", "INVALID"), ("", "INVALID"), ("CA-190001", "SLN_UNSUPPORTED")])
def test_invalid_input_never_reaches_epa(tmp_path: Path, raw: str, state: str) -> None:
    net = Net()
    svc, _ = service(net, tmp_path)
    r = svc.lookup(raw)
    assert r.state == state and r.products == [] and net.calls == []


def test_empty_epa_answer_is_not_found(tmp_path: Path) -> None:
    svc, _ = service(Net(ppls=b'{"items": []}'), tmp_path)
    r = svc.lookup("999-999")
    assert r.state == "NOT_FOUND" and r.products == [] and (r.resolution is None or r.resolution.preselected is None)


def test_returned_products_that_do_not_list_the_number_are_not_selectable(tmp_path: Path) -> None:
    svc, _ = service(Net(), tmp_path)
    r = svc.lookup("1-1")  # the mock still answers with Lannate, which has nothing to do with 1-1
    assert r.state == "NOT_FOUND"
    assert r.resolution is not None and r.resolution.candidates == [] and r.resolution.preselected is None


def test_schema_drift_is_reported_and_never_poisons_the_cache(tmp_path: Path) -> None:
    bad = copy.deepcopy(PAYLOAD)
    del bad["items"][0]["signal_word"]
    svc, store = service(Net(ppls=json.dumps(bad).encode()), tmp_path)
    r = svc.lookup("352-384")
    assert r.state == "SCHEMA_DRIFT" and "signal_word" in r.detail and r.products == []
    assert store.latest("ppls-json", "352-384") is None, "a rejected payload must not be served later as if it were valid"
    assert store.latest("ppls-json-rejected", "352-384") is not None  # kept for forensics


def test_non_json_body_is_schema_drift(tmp_path: Path) -> None:
    svc, _ = service(Net(ppls=b"<html>maintenance</html>"), tmp_path)
    assert svc.lookup("352-384").state == "SCHEMA_DRIFT"


def test_epa_down_with_no_cache_is_source_unavailable(tmp_path: Path) -> None:
    svc, _ = service(Net(ppls=503), tmp_path)
    r = svc.lookup("352-384")
    assert r.state == "SOURCE_UNAVAILABLE" and r.products == [] and not r.from_cache


def test_epa_down_with_cache_serves_it_but_marks_it_stale(tmp_path: Path) -> None:
    net = Net()
    svc, _ = service(net, tmp_path)
    assert svc.lookup("352-384").state == "OK"
    net.ppls = 503
    r = svc.lookup("352-384")
    assert r.state == "STALE_CACHE" and r.from_cache and r.products
    assert NOW in r.detail and "out of date" in r.detail


def test_corrupted_cache_is_not_served_when_epa_is_down(tmp_path: Path) -> None:
    net = Net()
    svc, store = service(net, tmp_path)
    ref = svc.lookup("352-384").snapshot
    assert ref is not None
    blob = store.root / "blobs" / ref.sha256[:2] / ref.sha256
    os.chmod(blob, stat.S_IWRITE | stat.S_IREAD)
    blob.write_bytes(b'{"items": []}')
    net.ppls = 503
    r = svc.lookup("352-384")
    assert r.state == "SOURCE_UNAVAILABLE" and r.products == []


# ------------------------------------------------------------------ label retrieval
def test_fetch_latest_label_records_id_url_and_hash(tmp_path: Path) -> None:
    pdf = make_pdf([TEXT_PAGE])
    net = Net(pdf=pdf)
    svc, store = service(net, tmp_path)
    f = svc.fetch_label(PRODUCT)
    assert f.state == "OK" and f.usable and f.label == LATEST
    assert f.url == LABEL_BASE + LATEST.pdffile and net.calls == [f.url]
    assert f.sha256 == sha256_bytes(pdf) and f.data == pdf and not f.from_cache
    assert f.snapshot is not None and store.get(f.snapshot) == pdf
    assert f.versions[0] == LATEST and f.text_layer is not None and f.text_layer.fully_text


def test_second_fetch_of_the_same_label_uses_the_verified_stored_copy(tmp_path: Path) -> None:
    net = Net(pdf=make_pdf([TEXT_PAGE]))
    svc, _ = service(net, tmp_path)
    first = svc.fetch_label(PRODUCT)
    second = svc.fetch_label(PRODUCT)
    assert second.from_cache and second.sha256 == first.sha256 and len(net.calls) == 1


def test_a_corrupted_stored_label_is_reported_not_silently_replaced(tmp_path: Path) -> None:
    net = Net(pdf=make_pdf([TEXT_PAGE]))
    svc, store = service(net, tmp_path)
    ref = svc.fetch_label(PRODUCT).snapshot
    assert ref is not None
    blob = store.root / "blobs" / ref.sha256[:2] / ref.sha256
    os.chmod(blob, stat.S_IWRITE | stat.S_IREAD)
    blob.write_bytes(make_pdf([["SYNTHETIC SUBSTITUTE"]]))
    f = svc.fetch_label(PRODUCT)
    assert f.state == "INTEGRITY_FAILED" and f.data is None and not f.usable and len(net.calls) == 1


def test_choosing_an_older_listed_version_fetches_that_exact_file(tmp_path: Path) -> None:
    net = Net(pdf=make_pdf([TEXT_PAGE]))
    svc, _ = service(net, tmp_path)
    older = versions_newest_first(PRODUCT)[1]
    f = svc.fetch_label(PRODUCT, older.label_file_id)
    assert f.state == "OK" and f.label == older and net.calls == [LABEL_BASE + older.pdffile]


def test_an_unlisted_version_is_refused_without_a_request(tmp_path: Path) -> None:
    net = Net(pdf=make_pdf([TEXT_PAGE]))
    svc, _ = service(net, tmp_path)
    f = svc.fetch_label(PRODUCT, "061842-00055-19990101")
    assert f.state == "LABEL_UNAVAILABLE" and net.calls == [] and f.data is None


def test_product_without_label_files_is_reported(tmp_path: Path) -> None:
    empty = copy.deepcopy(PRODUCT)
    empty.label_files = []
    svc, _ = service(Net(), tmp_path)
    assert svc.fetch_label(empty).state == "NO_LABEL_FILES"


@pytest.mark.parametrize("status", [404, 503])
def test_http_failure_is_label_unavailable(tmp_path: Path, status: int) -> None:
    svc, store = service(Net(pdf=status), tmp_path)
    f = svc.fetch_label(PRODUCT)
    assert f.state == "LABEL_UNAVAILABLE" and f.data is None and not f.usable
    assert store.latest("label-pdf", LATEST.label_file_id) is None


def test_html_error_page_served_as_pdf_is_rejected(tmp_path: Path) -> None:
    svc, store = service(Net(pdf=b"<html>error</html>"), tmp_path)
    assert svc.fetch_label(PRODUCT).state == "LABEL_UNAVAILABLE"
    assert store.history("label-pdf", LATEST.label_file_id) == []


def test_non_pdf_content_type_is_rejected(tmp_path: Path) -> None:
    svc, _ = service(Net(pdf=make_pdf([TEXT_PAGE]), ctype="text/html"), tmp_path)
    assert svc.fetch_label(PRODUCT).state == "LABEL_UNAVAILABLE"


def test_image_only_pdf_is_no_text_layer_and_not_usable(tmp_path: Path) -> None:
    svc, _ = service(Net(pdf=make_pdf([None, None])), tmp_path)
    f = svc.fetch_label(PRODUCT)
    assert f.state == "NO_TEXT_LAYER" and not f.usable and "OCR" in f.detail
    assert f.text_layer is not None and f.text_layer.ocr_required_pages == [1, 2]


def test_mixed_pdf_is_partial_and_names_the_pages_that_need_ocr(tmp_path: Path) -> None:
    svc, _ = service(Net(pdf=make_pdf([TEXT_PAGE, None, TEXT_PAGE])), tmp_path)
    f = svc.fetch_label(PRODUCT)
    assert f.state == "PARTIAL_TEXT_LAYER" and f.usable and "[2]" in f.detail
    assert f.text_layer is not None and f.text_layer.pages_of("NO_TEXT") == [2]


def test_unreadable_pdf_is_not_a_pdf_state_not_an_exception(tmp_path: Path) -> None:
    svc, _ = service(Net(pdf=b"%PDF-1.4\nthis is not a real pdf body"), tmp_path)
    f = svc.fetch_label(PRODUCT)
    assert f.state == "NOT_A_PDF" and not f.usable


# ------------------------------------------------------------------ staleness
def test_staleness_compares_against_epas_current_list() -> None:
    newest, older = versions_newest_first(PRODUCT)[0], versions_newest_first(PRODUCT)[-1]
    assert staleness(newest.label_file_id, PRODUCT) == "CURRENT"
    assert staleness(older.label_file_id, PRODUCT) == "STALE"
    assert staleness("061842-00055-19990101", PRODUCT) == "UNKNOWN_VERSION"
    assert staleness("", PRODUCT) == "UNKNOWN_VERSION"


def test_versions_are_listed_newest_first() -> None:
    dates = [v.accepted_date for v in versions_newest_first(PRODUCT)]
    assert dates == sorted(dates, reverse=True) and len(dates) > 1
