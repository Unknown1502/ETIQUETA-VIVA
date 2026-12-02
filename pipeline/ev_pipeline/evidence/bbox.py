"""Bounding-box geometry for statement evidence. Pure: no I/O, no clock, no randomness.

Coordinates are PDF points in pdfplumber's top-left system, `(x0, top, x1, bottom)`, inside the media box `(0, 0, width, height)`.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Final

BBox = tuple[float, float, float, float]

FULL_PAGE_AREA_RATIO: Final = 0.9  # a box covering 90% or more of the page is a page, not a statement
MIN_SIDE_PT: Final = 1.0
EDGE_TOLERANCE_PT: Final = 0.01


def union(boxes: Iterable[BBox]) -> BBox | None:
    """The smallest box containing every input box, or None when there are none."""
    items = list(boxes)
    if not items:
        return None
    return (min(b[0] for b in items), min(b[1] for b in items), max(b[2] for b in items), max(b[3] for b in items))


def rounded(box: BBox, places: int = 2) -> BBox:
    """Round outward (x0/top down, x1/bottom up) so the rounded box still contains everything the exact box contained."""
    f, eps = 10 ** places, 1e-6
    return (math.floor(box[0] * f + eps) / f, math.floor(box[1] * f + eps) / f, math.ceil(box[2] * f - eps) / f, math.ceil(box[3] * f - eps) / f)


def problem(box: BBox | None, width: float, height: float) -> str | None:
    """Why `box` is not an acceptable statement-level box on a `width` x `height` page, or None when it is acceptable."""
    if box is None:
        return "NO_BOX"
    if not all(math.isfinite(v) for v in box):
        return "NOT_FINITE"
    x0, top, x1, bottom = box
    if x1 - x0 < MIN_SIDE_PT or bottom - top < MIN_SIDE_PT:
        return "EMPTY"
    tol = EDGE_TOLERANCE_PT
    if x0 < -tol or top < -tol or x1 > width + tol or bottom > height + tol:
        return "OUTSIDE_MEDIA_BOX"
    if (x1 - x0) * (bottom - top) >= FULL_PAGE_AREA_RATIO * width * height:
        return "FULL_PAGE"
    return None


def with_margin(box: BBox, width: float, height: float, margin: float) -> BBox:
    """`box` grown by `margin` points on every side and clamped to the media box (used only for the crop raster)."""
    return (max(0.0, box[0] - margin), max(0.0, box[1] - margin), min(width, box[2] + margin), min(height, box[3] + margin))


def intersects(a: BBox, b: BBox) -> bool:
    """True when the boxes share a region of positive area."""
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def center_inside(word: BBox, box: BBox) -> bool:
    cx, cy = (word[0] + word[2]) / 2, (word[1] + word[3]) / 2
    return box[0] <= cx <= box[2] and box[1] <= cy <= box[3]


def safe_crop_box(box: BBox, words: list[BBox], width: float, height: float, margin: float) -> BBox | None:
    """The crop box: `box` plus `margin`, clipped on any side where the margin would take in a word that is not part of the
    statement (centre outside `box`), such as the other-language cell of a bilingual row. None when a foreign word overlaps the
    statement box itself, so no clean crop exists."""
    foreign = [w for w in words if not center_inside(w, box)]
    if any(intersects(w, box) for w in foreign):
        return None
    x0, top, x1, bottom = with_margin(box, width, height, margin)
    for w in foreign:
        if not intersects((x0, top, x1, bottom), w):
            continue
        if w[2] <= box[0]:
            x0 = max(x0, w[2])
        elif w[0] >= box[2]:
            x1 = min(x1, w[0])
        elif w[3] <= box[1]:
            top = max(top, w[3])
        else:
            bottom = min(bottom, w[1])
    final = (x0, top, x1, bottom)
    return None if any(intersects(final, w) for w in foreign) else final
