"""OCR boundary (docs/09 §2, DATA-009). OCR text is NEVER matched automatically and NEVER becomes Spanish content.

This module defines the interface only. No OCR engine is installed in this environment (no Tesseract), so the default engine
reports `OcrUnavailable`. A page that needs OCR is surfaced as OCR_REQUIRED with the reason, so a human can transcribe it.
When an engine is plugged in, its output is kept as UNVERIFIED text for a human to confirm; it is not eligible for matching.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


class OcrUnavailable(RuntimeError):
    """No OCR engine is installed/configured."""


@dataclass(frozen=True)
class OcrPage:
    page: int
    text: str
    mean_confidence: float  # 0..1 as reported by the engine; informational only
    engine: str


class OcrEngine(Protocol):
    name: str

    def ocr_page(self, pdf_bytes: bytes, page: int) -> OcrPage: ...


class NullOcr:
    """Default engine: always unavailable. Never returns text."""

    name = "none"

    def ocr_page(self, pdf_bytes: bytes, page: int) -> OcrPage:
        raise OcrUnavailable("no OCR engine is installed; the page must be transcribed by a person")
