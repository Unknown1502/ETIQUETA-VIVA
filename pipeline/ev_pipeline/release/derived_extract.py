"""Derived page-range extract of a composite PDF (N4).

The Paraquat PPLS file holds two source documents: the 2022-08-24 main label (physical pages 1-40) and the 2018-08-31 bilingual
supplement (pages 41-49), whose Spanish is pending human review. Workers may receive the main label only, so this module writes a
new PDF containing physical pages 1-40 copied with pypdf (pypdfium2 page import was rejected: its output bytes differed between
runs). It is a derived extract, not an EPA-published original:
it has its own SHA-256, and it records the parent container SHA-256 and the page range it was taken from.

Verification re-opens the written file and requires the exact page count and, for every page, the same decoded content-stream
SHA-256 as the corresponding parent page (so page order and content are preserved and no other page is present).
"""

from __future__ import annotations

import hashlib
import io
from importlib.metadata import version
from pathlib import Path
from typing import Any

import pdfplumber

from ev_pipeline.evidence.build import page_content_sha256

METHOD = ("pypdf PdfWriter.add_page(parent.pages[first-1 .. last-1]) with a file identifier derived from the parent SHA-256 and range; "
          "verified per page by decoded content-stream SHA-256 against the parent")


class ExtractError(RuntimeError):
    pass


def _extract_bytes(parent: Path, first: int, last: int) -> bytes:
    """Copy parent pages first..last with pypdf. The file identifier is derived from the parent hash and range, not random,
    and no creation/modification date is written, so equal inputs give equal bytes."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import ArrayObject, ByteStringObject, NameObject, TextStringObject

    reader = PdfReader(str(parent))
    writer = PdfWriter()
    for index in range(first - 1, last):
        writer.add_page(reader.pages[index])
    ident = hashlib.sha256(f"{hashlib.sha256(parent.read_bytes()).hexdigest()}|{first}-{last}".encode()).digest()[:16]
    writer._ID = ArrayObject([ByteStringObject(ident), ByteStringObject(ident)])  # deterministic file identifier
    writer._info.get_object()[NameObject("/Producer")] = TextStringObject("Etiqueta Viva derived page extract")  # type: ignore[union-attr]
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def page_hashes(path_or_bytes: Path | bytes, pages: range) -> list[str]:
    source = io.BytesIO(path_or_bytes) if isinstance(path_or_bytes, bytes) else path_or_bytes
    with pdfplumber.open(source) as pdf:
        return [page_content_sha256(pdf, n) for n in pages]


def build_extract(parent: Path, parent_sha256: str, first: int, last: int) -> tuple[bytes, dict[str, Any]]:
    """The extract bytes and their verification record. Raises ExtractError rather than ever returning an unverified file."""
    raw = parent.read_bytes()
    if hashlib.sha256(raw).hexdigest() != parent_sha256:
        raise ExtractError("parent PDF hash differs from the expected container hash")
    data = _extract_bytes(parent, first, last)
    if _extract_bytes(parent, first, last) != data:
        raise ExtractError("page extraction is not deterministic on this machine")
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        count = len(pdf.pages)
    expected = page_hashes(parent, range(first, last + 1))
    actual = page_hashes(data, range(1, count + 1))
    if count != last - first + 1 or actual != expected:
        raise ExtractError(f"extract has {count} pages or page content differs from parent pages {first}-{last}")
    with pdfplumber.open(parent) as pdf:
        parent_pages = len(pdf.pages)
    excluded = page_hashes(parent, range(last + 1, parent_pages + 1))
    if set(excluded) & set(actual):
        raise ExtractError("an excluded parent page has the same content as an extracted page")
    return data, {
        "kind": "DERIVED_PAGE_EXTRACT", "method": METHOD, "tool": f"pypdf {version('pypdf')}",
        "parentContainerSha256": parent_sha256, "parentPageCount": parent_pages, "parentPageRange": [first, last], "pageCount": count,
        "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "pageContentSha256": actual,
        "excludedParentPages": [last + 1, parent_pages], "excludedPageContentSha256": excluded,
        "disclosure": "Derived extract of physical pages {}-{} of the source PDF. Not an independently published EPA file.".format(first, last),
    }
