"""Immutable snapshot store for fetched EPA data (docs/08 §6, DATA-004, DATA-005).

* Blobs are content-addressed (`blobs/<sha[:2]>/<sha>`): a blob is written once and never changed. Reading re-hashes it, so silent
  corruption or tampering raises `SnapshotCorrupt` instead of returning bad bytes.
* `index.jsonl` is append-only and hash-chained (each record carries the hash of the previous record). Editing or deleting a past
  line is detectable by `verify()`.
* Nothing here talks to the network or reads the wall clock: callers pass `fetched_at`.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ev_pipeline.util import canonical_json, sha256_bytes, sha256_text

GENESIS = "0" * 64


class SnapshotError(RuntimeError):
    pass


class SnapshotMissing(SnapshotError):
    pass


class SnapshotCorrupt(SnapshotError):
    pass


@dataclass(frozen=True)
class SnapshotRef:
    seq: int
    kind: str  # "ppls-json" | "label-pdf" | ...
    key: str  # e.g. registration number or label file id
    sha256: str
    bytes: int
    source_url: str
    fetched_at: str  # ISO-8601, supplied by the caller
    meta: dict[str, Any]
    record_hash: str


def _record_hash(body: dict[str, Any], prev: str) -> str:
    return sha256_text(prev + canonical_json(body))


class SnapshotStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        self._index = self.root / "index.jsonl"
        (self.root / "blobs").mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------- blobs
    def _blob_path(self, sha: str) -> Path:
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise SnapshotError(f"not a sha256 hex digest: {sha!r}")
        return self.root / "blobs" / sha[:2] / sha

    def _write_blob(self, data: bytes) -> str:
        sha = sha256_bytes(data)
        path = self._blob_path(sha)
        if path.exists():
            return sha  # same content: immutable, nothing to do (a corrupted existing blob is caught on read)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(data)
        os.replace(tmp, path)
        os.chmod(path, stat.S_IREAD)  # best effort read-only marker; integrity rests on the hash check, not on permissions
        return sha

    def read_blob(self, sha: str) -> bytes:
        path = self._blob_path(sha)
        if not path.exists():
            raise SnapshotMissing(sha)
        data = path.read_bytes()
        if sha256_bytes(data) != sha:
            raise SnapshotCorrupt(f"blob {sha} does not match its content hash")
        return data

    # ------------------------------------------------------------- index
    def _records(self) -> list[dict[str, Any]]:
        if not self._index.exists():
            return []
        out: list[dict[str, Any]] = []
        for n, line in enumerate(self._index.read_text(encoding="utf-8").splitlines(), start=1):
            if not line.strip():
                continue
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SnapshotCorrupt(f"index line {n} is not valid JSON") from exc
        return out

    def put(self, kind: str, key: str, data: bytes, *, source_url: str, fetched_at: str, meta: dict[str, Any] | None = None) -> SnapshotRef:
        """Store `data` and append an index record. Re-putting identical bytes still appends (it records a new fetch)."""
        recs = self._records()
        self._check_chain(recs)
        sha = self._write_blob(data)
        body = {
            "seq": len(recs) + 1, "kind": kind, "key": key, "sha256": sha, "bytes": len(data),
            "sourceUrl": source_url, "fetchedAt": fetched_at, "meta": meta or {},
        }
        prev = recs[-1]["recordHash"] if recs else GENESIS
        rec = {**body, "prev": prev, "recordHash": _record_hash(body, prev)}
        with self._index.open("a", encoding="utf-8", newline="\n") as fh:
            fh.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
            fh.flush()
            os.fsync(fh.fileno())
        return self._ref(rec)

    @staticmethod
    def _ref(r: dict[str, Any]) -> SnapshotRef:
        return SnapshotRef(r["seq"], r["kind"], r["key"], r["sha256"], r["bytes"], r["sourceUrl"], r["fetchedAt"], r["meta"], r["recordHash"])

    def history(self, kind: str, key: str) -> list[SnapshotRef]:
        return [self._ref(r) for r in self._records() if r["kind"] == kind and r["key"] == key]

    def latest(self, kind: str, key: str) -> SnapshotRef | None:
        h = self.history(kind, key)
        return h[-1] if h else None

    def get(self, ref: SnapshotRef) -> bytes:
        """Bytes of a snapshot, re-verified against both the record and the blob hash."""
        data = self.read_blob(ref.sha256)
        if len(data) != ref.bytes:
            raise SnapshotCorrupt(f"blob {ref.sha256} length differs from its index record")
        return data

    # ------------------------------------------------------------- verification
    @staticmethod
    def _check_chain(recs: list[dict[str, Any]]) -> None:
        prev = GENESIS
        for i, r in enumerate(recs, start=1):
            body = {k: v for k, v in r.items() if k not in ("prev", "recordHash")}
            if r.get("seq") != i:
                raise SnapshotCorrupt(f"record {i}: sequence number is {r.get('seq')}")
            if r.get("prev") != prev or r.get("recordHash") != _record_hash(body, prev):
                raise SnapshotCorrupt(f"record {i}: hash chain broken (an index line was edited, removed or reordered)")
            prev = r["recordHash"]

    def verify(self) -> list[str]:
        """Return a list of problems (empty = intact): broken chain, missing blobs, blobs that no longer match their hash."""
        problems: list[str] = []
        try:
            recs = self._records()
            self._check_chain(recs)
        except SnapshotCorrupt as exc:
            return [str(exc)]
        for r in recs:
            try:
                self.get(self._ref(r))
            except SnapshotError as exc:
                problems.append(f"record {r['seq']} ({r['kind']} {r['key']}): {exc!r}")
        return problems
