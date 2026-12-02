"""The session guard that keeps tests from modifying production data actually detects changes."""

from __future__ import annotations

from pathlib import Path

from protected_paths import PROTECTED, changed, snapshot


def test_snapshot_detects_modified_added_and_removed_files(tmp_path: Path) -> None:
    area = tmp_path / "data" / "review-candidates"
    area.mkdir(parents=True)
    (area / "keep.json").write_text("same", encoding="utf-8")
    (area / "edit.json").write_text("before", encoding="utf-8")
    (area / "gone.json").write_text("x", encoding="utf-8")
    before = snapshot(tmp_path, ("data/review-candidates",))
    (area / "edit.json").write_text("after", encoding="utf-8")
    (area / "gone.json").unlink()
    (area / "new.json").write_text("y", encoding="utf-8")
    assert changed(before, snapshot(tmp_path, ("data/review-candidates",))) == [
        "data/review-candidates/edit.json", "data/review-candidates/gone.json", "data/review-candidates/new.json"]


def test_protected_set_covers_g1_packet_reviewer_data_and_catalog() -> None:
    for rel in ("benchmark/g1/corpus", "benchmark/g1/gold", "reports/release/source-candidates", "data/review-candidates", "app/public/data"):
        assert rel in PROTECTED
