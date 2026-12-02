"""Immutable snapshot store (DATA-004/005): content addressing, hash-verified reads, tamper-evident index."""

from __future__ import annotations

import os
import stat
from pathlib import Path

import pytest

from ev_pipeline.snapshot.store import SnapshotCorrupt, SnapshotError, SnapshotMissing, SnapshotStore
from ev_pipeline.util import sha256_bytes

URL = "https://example.invalid/synthetic"
T = "2026-01-01T00:00:00+00:00"


def put(s: SnapshotStore, key: str = "k", data: bytes = b"hello", kind: str = "ppls-json"):
    return s.put(kind, key, data, source_url=URL, fetched_at=T)


def writable(p: Path) -> None:
    os.chmod(p, stat.S_IWRITE | stat.S_IREAD)


def test_round_trip_returns_identical_bytes_and_records_provenance(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    ref = s.put("label-pdf", "061842-00055-20250729", b"%PDF-1.4 data", source_url=URL, fetched_at=T, meta={"acceptedDate": "2025-07-29"})
    assert ref.sha256 == sha256_bytes(b"%PDF-1.4 data") and ref.bytes == 13
    assert (ref.source_url, ref.fetched_at, ref.seq) == (URL, T, 1)
    assert s.get(ref) == b"%PDF-1.4 data"
    assert s.latest("label-pdf", "061842-00055-20250729") == ref
    assert s.verify() == []


def test_identical_bytes_share_one_blob_but_each_fetch_is_recorded(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    a, b = put(s), put(s)
    assert a.sha256 == b.sha256 and (a.seq, b.seq) == (1, 2)
    assert len(list((tmp_path / "blobs").rglob("*.*"))) == 0 and len([p for p in (tmp_path / "blobs").rglob("*") if p.is_file()]) == 1
    assert len(s.history("ppls-json", "k")) == 2


def test_changed_content_creates_a_new_blob_and_leaves_the_old_one_readable(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    old = put(s, data=b"version one")
    new = put(s, data=b"version two")
    assert old.sha256 != new.sha256
    assert s.get(old) == b"version one"  # never overwritten
    assert s.latest("ppls-json", "k") == new
    assert [r.seq for r in s.history("ppls-json", "k")] == [1, 2]


def test_modified_blob_is_detected_on_read(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    ref = put(s, data=b"original")
    blob = tmp_path / "blobs" / ref.sha256[:2] / ref.sha256
    writable(blob)
    blob.write_bytes(b"tampered")
    with pytest.raises(SnapshotCorrupt):
        s.get(ref)
    assert any("record 1" in p for p in s.verify())


def test_same_length_substitution_is_still_detected(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    ref = put(s, data=b"AAAAAAAA")
    blob = tmp_path / "blobs" / ref.sha256[:2] / ref.sha256
    writable(blob)
    blob.write_bytes(b"BBBBBBBB")
    with pytest.raises(SnapshotCorrupt):
        s.get(ref)


def test_missing_blob_is_reported_as_missing_not_empty(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    ref = put(s)
    blob = tmp_path / "blobs" / ref.sha256[:2] / ref.sha256
    writable(blob)
    blob.unlink()
    with pytest.raises(SnapshotMissing):
        s.get(ref)
    assert s.verify()


def test_editing_an_index_line_breaks_the_chain(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    put(s, "a", b"1")
    put(s, "b", b"2")
    idx = tmp_path / "index.jsonl"
    idx.write_text(idx.read_text(encoding="utf-8").replace('"key": "a"', '"key": "z"', 1).replace('"key":"a"', '"key":"z"', 1), encoding="utf-8")
    problems = s.verify()
    assert problems and "chain" in problems[0]
    with pytest.raises(SnapshotCorrupt):
        put(s, "c", b"3")  # refuses to extend a broken chain


def test_deleting_or_reordering_index_lines_is_detected(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    for i in range(3):
        put(s, f"k{i}", bytes([i]))
    idx = tmp_path / "index.jsonl"
    lines = idx.read_text(encoding="utf-8").splitlines()
    idx.write_text("\n".join([lines[0], lines[2]]) + "\n", encoding="utf-8")  # drop the middle line
    assert s.verify()
    idx.write_text("\n".join([lines[1], lines[0], lines[2]]) + "\n", encoding="utf-8")  # reorder
    assert s.verify()


def test_a_non_json_index_line_is_corruption_not_a_crash(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    put(s)
    with (tmp_path / "index.jsonl").open("a", encoding="utf-8") as fh:
        fh.write("not json\n")
    assert s.verify()


@pytest.mark.parametrize("bad", ["../../etc/passwd", "abc", "", "G" * 64, ("a" * 63) + "/", "A" * 64])
def test_blob_lookup_rejects_anything_that_is_not_a_lowercase_sha256(tmp_path: Path, bad: str) -> None:
    with pytest.raises(SnapshotError):
        SnapshotStore(tmp_path).read_blob(bad)


def test_empty_store_has_no_latest_and_verifies(tmp_path: Path) -> None:
    s = SnapshotStore(tmp_path)
    assert s.latest("ppls-json", "x") is None and s.history("ppls-json", "x") == [] and s.verify() == []


def test_store_survives_reopen(tmp_path: Path) -> None:
    ref = put(SnapshotStore(tmp_path))
    again = SnapshotStore(tmp_path)
    assert again.latest("ppls-json", "k") == ref and again.get(ref) == b"hello"
