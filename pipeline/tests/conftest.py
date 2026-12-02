"""Session-wide guard: the test run must leave protected production data byte-identical (NEXT-RELEASE-BLOCKERS Task 2)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from protected_paths import changed, snapshot


@pytest.fixture(scope="session", autouse=True)
def _protected_production_data_is_unchanged() -> Iterator[None]:
    before = snapshot()
    yield
    diff = changed(before, snapshot())
    assert not diff, f"tests modified protected production data (use tmp_path): {diff[:20]}"
