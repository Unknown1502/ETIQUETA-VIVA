"""IT-PPLS-01/02, IT-LABEL-01, UT-ALIAS-01 (task 0.2). Requirements: 2.1-2.4, 3.1.

Transport is mocked except the single live recording in fixtures/ppls_352-384.json (see its .meta.json).
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import httpx
import pytest

from ev_pipeline.labels.download import MAX_BYTES, download_label, label_url
from ev_pipeline.ppls.client import BACKOFF_S, LABEL_BASE, PPLS_BASE, EpaSession, FetchError
from ev_pipeline.ppls.schema import LabelFile, SchemaDriftError, validate_response

FIX = Path(__file__).parent / "fixtures"
RAW = (FIX / "ppls_352-384.json").read_bytes()
PAYLOAD = json.loads(RAW)


class FakeTime:
    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, s: float) -> None:
        self.sleeps.append(s)
        self.now += s


def session(handler, ft: FakeTime | None = None) -> tuple[EpaSession, FakeTime]:
    ft = ft or FakeTime()
    return EpaSession(transport=httpx.MockTransport(handler), sleep=ft.sleep, clock=ft.clock), ft


# ---------------------------------------------------------------- fixture integrity
def test_fixture_matches_its_recorded_hash() -> None:
    meta = json.loads((FIX / "ppls_352-384.meta.json").read_text(encoding="utf-8"))
    assert hashlib.sha256(RAW).hexdigest() == meta["sha256"]
    assert len(RAW) == meta["bytes"]


# ---------------------------------------------------------------- IT-PPLS-01: validation on the live recording
def test_live_fixture_validates_and_transfer_is_visible() -> None:
    (p,) = validate_response("352-384", PAYLOAD)
    assert p.query_reg_no == "352-384"
    assert p.product_id == "61842-55"  # current registration differs from the query (transfer)
    assert p.product_id != p.query_reg_no
    assert p.product_status == "Active"
    assert p.signal_word == "Danger"
    assert p.rup is True
    assert p.label_files, "at least one label version"
    assert all(lf.label_file_id + ".pdf" == lf.pdffile for lf in p.label_files)
    latest = p.latest_label()
    assert latest is not None
    assert latest.accepted_date == max(lf.accepted_date for lf in p.label_files)


def test_alias_inputs_are_present_in_fixture() -> None:
    """UT-ALIAS-01 input data: previous registration and per-file registration numbers are available."""
    item = PAYLOAD["items"][0]
    prev = {t["previous_eparegno"] for t in item["transfer_history"]}
    assert "352-384" in prev
    assert {pf["epa_reg_num"] for pf in item["pdffiles"]}  # non-empty


# ---------------------------------------------------------------- IT-PPLS-02: schema drift
@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.pop("items"),
        lambda d: d.update(items="not a list"),
        lambda d: d["items"][0].pop("eparegno"),
        lambda d: d["items"][0].update(eparegno="not-a-regno"),
        lambda d: d["items"][0].pop("pdffiles"),
        lambda d: d["items"][0]["pdffiles"][0].update(pdffile="bad.pdf"),
        lambda d: d["items"][0]["pdffiles"][0].update(pdffile_accepted_date="2025-07-29"),
    ],
)
def test_schema_drift_is_rejected(mutate) -> None:
    d = copy.deepcopy(PAYLOAD)
    mutate(d)
    with pytest.raises(SchemaDriftError):
        validate_response("352-384", d)


def test_unknown_fields_are_reported_not_fatal() -> None:
    d = copy.deepcopy(PAYLOAD)
    d["items"][0]["new_field"] = 1
    (p,) = validate_response("352-384", d)
    assert p.drift_info == ["new_field"]


# ---------------------------------------------------------------- client: rate limit, retries, 404
def test_client_throttles_to_one_request_per_second() -> None:
    sess, ft = session(lambda r: httpx.Response(200, json=PAYLOAD))
    sess.get_product_json("352-384")
    sess.get_product_json("352-384")
    assert sum(ft.sleeps) >= 1.0 - 1e-9


def test_client_retries_429_then_succeeds_with_backoff() -> None:
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(429) if calls["n"] == 1 else httpx.Response(200, json=PAYLOAD)

    sess, ft = session(h)
    payload, raw = sess.get_product_json("352-384")
    assert calls["n"] == 2 and payload == PAYLOAD and BACKOFF_S[0] in ft.sleeps


def test_client_never_retries_404() -> None:
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(404)

    sess, _ = session(h)
    with pytest.raises(FetchError) as ei:
        sess.get_product_json("1-1")
    assert ei.value.status == 404 and calls["n"] == 1


def test_client_gives_up_after_three_retries_on_503() -> None:
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        return httpx.Response(503)

    sess, ft = session(h)
    with pytest.raises(FetchError):
        sess.get_product_json("352-384")
    assert calls["n"] == 4  # initial + 3 retries
    assert [s for s in ft.sleeps if s in BACKOFF_S] == list(BACKOFF_S)


def test_client_retries_timeouts() -> None:
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("slow", request=r)
        return httpx.Response(200, json=PAYLOAD)

    sess, _ = session(h)
    sess.get_product_json("352-384")
    assert calls["n"] == 3


def test_client_retries_truncated_body_then_gives_a_fetch_error_not_a_raw_httpx_exception() -> None:
    """Regression: a 22 MB label download was cut off mid-body (RemoteProtocolError) and crashed corpus selection."""
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        raise httpx.RemoteProtocolError("peer closed connection without sending complete message body", request=r)

    sess, _ = session(h)
    with pytest.raises(FetchError) as ei:
        sess.get_product_json("352-384")
    assert calls["n"] == 4 and ei.value.status is None


def test_client_recovers_when_a_dropped_connection_succeeds_on_retry() -> None:
    calls = {"n": 0}

    def h(r: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ReadError("connection reset", request=r)
        return httpx.Response(200, json=PAYLOAD)

    sess, _ = session(h)
    sess.get_product_json("352-384")
    assert calls["n"] == 2


def test_client_sends_descriptive_user_agent_without_personal_data() -> None:
    seen: list[str] = []

    def h(r: httpx.Request) -> httpx.Response:
        seen.append(r.headers["user-agent"])
        return httpx.Response(200, json=PAYLOAD)

    sess, _ = session(h)
    sess.get_product_json("352-384")
    assert seen[0].startswith("EtiquetaViva-pipeline/") and "@" not in seen[0]


# ---------------------------------------------------------------- IT-LABEL-01: downloader
LABEL = LabelFile("061842-00055-20250729", "061842-00055-20250729.pdf", "61842-55", "2025-07-29")


def test_label_url_comes_only_from_validated_pdffile() -> None:
    assert label_url(LABEL) == LABEL_BASE + "061842-00055-20250729.pdf"
    bad = LabelFile("x", "../../etc/passwd", "1-1", "2025-01-01")
    with pytest.raises(ValueError):
        label_url(bad)


def test_download_accepts_valid_pdf_and_records_hash() -> None:
    body = b"%PDF-1.7\nfake body for transport test\n%%EOF"
    sess, _ = session(lambda r: httpx.Response(200, content=body, headers={"content-type": "application/pdf"}))
    d = download_label(sess, LABEL)
    assert d.sha256 == hashlib.sha256(body).hexdigest() and d.bytes == len(body) and d.url.endswith(LABEL.pdffile)


@pytest.mark.parametrize(
    ("body", "ctype"),
    [(b"<html>no</html>", "text/html"), (b"not a pdf at all", "application/pdf")],
)
def test_download_rejects_non_pdf(body: bytes, ctype: str) -> None:
    sess, _ = session(lambda r: httpx.Response(200, content=body, headers={"content-type": ctype}))
    with pytest.raises(FetchError):
        download_label(sess, LABEL)


def test_download_rejects_oversize(monkeypatch: pytest.MonkeyPatch) -> None:
    import ev_pipeline.labels.download as dl

    monkeypatch.setattr(dl, "MAX_BYTES", 10)
    sess, _ = session(lambda r: httpx.Response(200, content=b"%PDF" + b"x" * 50, headers={"content-type": "application/pdf"}))
    with pytest.raises(FetchError):
        download_label(sess, LABEL)
    assert MAX_BYTES == 50 * 1024 * 1024


def test_urls_point_at_the_documented_hosts() -> None:
    assert PPLS_BASE == "https://ordspub.epa.gov/ords/pesticides/cswu/ppls/"
    assert LABEL_BASE == "https://www3.epa.gov/pesticides/chem_search/ppls/"
