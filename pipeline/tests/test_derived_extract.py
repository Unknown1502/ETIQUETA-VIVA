"""Derived page-range extract (N4). SYNTHETIC PDFs only; the real extract is checked in test_accepted_sources."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pdfplumber
import pytest
from reportlab.pdfgen import canvas

from ev_pipeline.release.derived_extract import ExtractError, build_extract, page_hashes


def _pdf(path: Path, texts: list[str]) -> str:
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(612, 792), invariant=1)
    for text in texts:
        c.drawString(72, 720, text)
        c.showPage()
    c.save()
    path.write_bytes(buf.getvalue())
    return hashlib.sha256(buf.getvalue()).hexdigest()


def test_extract_keeps_exactly_the_requested_pages_in_order_and_is_deterministic(tmp_path: Path) -> None:
    parent = tmp_path / "composite.pdf"
    sha = _pdf(parent, [f"SYNTHETIC PAGE {n}" for n in range(1, 6)])
    data, record = build_extract(parent, sha, 1, 3)
    assert build_extract(parent, sha, 1, 3)[0] == data  # equal inputs, equal bytes
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        assert [page.extract_text() for page in pdf.pages] == ["SYNTHETIC PAGE 1", "SYNTHETIC PAGE 2", "SYNTHETIC PAGE 3"]
    assert page_hashes(data, range(1, 4)) == page_hashes(parent, range(1, 4)) == record["pageContentSha256"]
    assert not set(record["excludedPageContentSha256"]) & set(record["pageContentSha256"])
    assert (record["kind"], record["parentContainerSha256"], record["parentPageRange"], record["pageCount"], record["excludedParentPages"]) == (
        "DERIVED_PAGE_EXTRACT", sha, [1, 3], 3, [4, 5])
    assert record["sha256"] == hashlib.sha256(data).hexdigest() != sha and record["bytes"] == len(data)
    assert "Not an independently published EPA file" in record["disclosure"]


def test_extract_refuses_a_parent_whose_hash_differs(tmp_path: Path) -> None:
    parent = tmp_path / "composite.pdf"
    _pdf(parent, ["SYNTHETIC PAGE 1", "SYNTHETIC PAGE 2"])
    with pytest.raises(ExtractError, match="hash"):
        build_extract(parent, "0" * 64, 1, 1)


def test_extract_fails_closed_when_an_excluded_page_cannot_be_told_apart(tmp_path: Path) -> None:
    parent = tmp_path / "composite.pdf"
    sha = _pdf(parent, ["SYNTHETIC PAGE A", "SYNTHETIC PAGE B", "SYNTHETIC PAGE A"])  # page 3 repeats page 1's content
    with pytest.raises(ExtractError, match="excluded parent page"):
        build_extract(parent, sha, 1, 2)
