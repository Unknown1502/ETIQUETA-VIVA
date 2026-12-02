"""Production data no test may modify: frozen G1 data, the accepted evidence packet, source documents, reviewer data and the catalog.

Used by the session guard in conftest.py. Tests write only under pytest's tmp_path.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROTECTED: tuple[str, ...] = (
    "benchmark/g1/corpus",
    "benchmark/g1/gold",
    "benchmark/g1/audit",
    "benchmark/g1/results",
    "reports/release/source-candidates",
    "data/source-documents",
    "data/source-evidence",
    "data/registration-relationships",
    "data/review-candidates",
    "data/guide",
    "app/public/data",
)


def snapshot(root: Path = ROOT, protected: Iterable[str] = PROTECTED) -> dict[str, str]:
    """SHA-256 of every file under the protected paths, keyed by root-relative POSIX path."""
    out: dict[str, str] = {}
    for rel in protected:
        base = root / rel
        if base.is_file():
            files = [base]
        elif base.is_dir():
            files = sorted(p for p in base.rglob("*") if p.is_file() and "__pycache__" not in p.parts)
        else:
            continue
        for path in files:
            out[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def changed(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Files added, removed or modified between two snapshots."""
    return sorted(key for key in before.keys() | after.keys() if before.get(key) != after.get(key))
