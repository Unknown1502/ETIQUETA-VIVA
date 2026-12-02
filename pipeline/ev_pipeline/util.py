"""Small shared helpers: hashing and canonical JSON (I/O-free)."""

from __future__ import annotations

import hashlib
import json
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def canonical_json(obj: Any) -> str:
    """Sorted keys, UTF-8, no insignificant whitespace. Used for anything that is hashed."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def portable_canonical(obj: Any) -> str:
    """Canonical JSON that Python and JavaScript produce identically, so a hash computed at build time verifies in the browser.

    Differences from `canonical_json`: an integral float is written as an integer (`72.0` -> `72`, as JavaScript does), non-finite
    numbers are refused, and only JSON types are accepted. Keys are sorted by code point (all package keys are ASCII).
    """
    if obj is None or isinstance(obj, bool):
        return json.dumps(obj)
    if isinstance(obj, int):
        return str(obj)
    if isinstance(obj, float):
        if obj != obj or obj in (float("inf"), float("-inf")):
            raise ValueError("non-finite number in a hashed document")
        if abs(obj) >= 1e15 or (obj != 0 and abs(obj) < 1e-4 and obj != int(obj)):
            raise ValueError("number outside the range where Python and JavaScript format floats identically")
        return str(int(obj)) if obj == int(obj) else repr(obj)
    if isinstance(obj, str):
        return json.dumps(obj, ensure_ascii=False)
    if isinstance(obj, (list, tuple)):
        return "[" + ",".join(portable_canonical(v) for v in obj) + "]"
    if isinstance(obj, dict):
        if not all(isinstance(k, str) for k in obj):
            raise ValueError("object keys must be strings")
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + portable_canonical(obj[k]) for k in sorted(obj)) + "}"
    raise ValueError(f"not a JSON type: {type(obj).__name__}")


def pretty_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n"
