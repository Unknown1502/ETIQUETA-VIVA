"""Label PDF download (docs/08 §4, DATA-002). URLs are built only from validated `pdffile` values."""

from __future__ import annotations

import builtins
from dataclasses import dataclass

from ev_pipeline.ppls.client import LABEL_BASE, EpaSession, FetchError
from ev_pipeline.ppls.schema import PDFFILE_RE, LabelFile
from ev_pipeline.util import sha256_bytes

MAX_BYTES = 50 * 1024 * 1024


@dataclass(frozen=True)
class DownloadedLabel:
    label_file_id: str
    url: str
    sha256: str
    bytes: int
    content_type: str
    data: builtins.bytes  # `bytes` above is the size field, so the builtin type is named explicitly


def label_url(label: LabelFile) -> str:
    if not PDFFILE_RE.match(label.pdffile):
        raise ValueError(f"refusing to build URL from unvalidated pdffile {label.pdffile!r}")
    return LABEL_BASE + label.pdffile


def download_label(session: EpaSession, label: LabelFile) -> DownloadedLabel:
    url = label_url(label)
    resp = session.get(url, read_timeout_s=180.0)
    ctype = resp.headers.get("content-type", "")
    data = resp.content
    if "pdf" not in ctype.lower():
        raise FetchError(url, resp.status_code, f"content type is not PDF: {ctype}")
    if len(data) > MAX_BYTES:
        raise FetchError(url, resp.status_code, f"file too large: {len(data)} bytes")
    if not data.startswith(b"%PDF"):
        raise FetchError(url, resp.status_code, "body does not start with %PDF")
    return DownloadedLabel(
        label_file_id=label.label_file_id,
        url=url,
        sha256=sha256_bytes(data),
        bytes=len(data),
        content_type=ctype,
        data=data,
    )
