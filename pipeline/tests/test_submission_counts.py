"""F-13 (final audit 2026-12-02): the Python test counts quoted in the submission documents must be one of the two honest kinds of run, stated as such,
and must add up to the number of tests that pytest collects. Reads two Markdown files and runs `pytest --collect-only` (collection only: nothing is
executed, and nothing under reports/g1 or any other protected folder is written). SYNTHETIC: no Spanish, no safety content.

The checklist carries one machine-readable marker, written when the numbers are updated:

    <!-- pytest-protected-safe passed=P skipped=S deselected=D -->

`passed + skipped + deselected` must equal the collected count; `deselected` must be 1 (the test that re-runs the protected G1 generator); and
DEVPOST.md must quote the same passed number and say that the figure is from a protected-safe run.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "pipeline"
DEVPOST = (ROOT / "docs" / "submission" / "DEVPOST.md").read_text(encoding="utf-8")
CHECKLIST = (ROOT / "docs" / "submission" / "FINAL-SUBMISSION-CHECKLIST.md").read_text(encoding="utf-8")
MARKER = re.compile(r"<!-- pytest-protected-safe passed=(\d+) skipped=(\d+) deselected=(\d+) -->")
REGENERATING_TEST = "tests/test_g1d_packets.py::test_packet_generation_is_reproducible"


def collected() -> int:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    run = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=PIPELINE, env=env, capture_output=True, text=True, timeout=300)
    match = re.search(r"(\d+) tests? collected", run.stdout)
    assert match is not None, run.stdout[-400:] + run.stderr[-400:]
    return int(match.group(1))


def test_the_checklist_carries_the_protected_safe_run_marker() -> None:
    assert MARKER.search(CHECKLIST) is not None, "FINAL-SUBMISSION-CHECKLIST.md has no `pytest-protected-safe` marker line"


def test_the_documented_counts_add_up_to_the_collected_tests() -> None:
    found = MARKER.search(CHECKLIST)
    assert found is not None
    passed, skipped, deselected = (int(g) for g in found.groups())
    assert deselected == 1, "the protected-safe run deselects exactly the one G1-regenerating test"
    assert passed + skipped + deselected == collected(), "documented passed + skipped + deselected differs from the tests pytest collects: the numbers are stale"


def test_the_regenerating_test_still_exists_and_the_documents_name_it_as_deselected() -> None:
    source = (PIPELINE / "tests" / "test_g1d_packets.py").read_text(encoding="utf-8")
    assert "def test_packet_generation_is_reproducible" in source
    assert REGENERATING_TEST in CHECKLIST and REGENERATING_TEST.split("::")[1] in DEVPOST


def test_devpost_quotes_the_same_passed_number_as_a_protected_safe_run_and_never_claims_the_deselected_test_passed() -> None:
    found = MARKER.search(CHECKLIST)
    assert found is not None
    passed = int(found.group(1))
    line = next((ln for ln in DEVPOST.splitlines() if "Python tests" in ln), "")
    assert f"{passed:,} Python tests passed" in line
    assert "deselected" in line and "protected" in line


def test_devpost_states_no_other_python_pass_count_as_current() -> None:
    found = MARKER.search(CHECKLIST)
    assert found is not None
    quoted = set(re.findall(r"([\d,]+) Python tests passed", DEVPOST))
    assert quoted == {f"{int(found.group(1)):,}"}, quoted
