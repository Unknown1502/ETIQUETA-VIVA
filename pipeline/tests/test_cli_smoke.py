"""Task 0.1.1: help lists all subcommands; stubs exit 2. Requirements: 17.1."""

from __future__ import annotations

import pytest

from ev_pipeline import cli


def test_help_lists_all_subcommands(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as ei:
        cli.main(["--help"])
    assert ei.value.code == 0
    out = capsys.readouterr().out
    for name in ("ppls", "labels", "guide", "segment", "match", "package", "audio", "bench", "refresh", "gold"):
        assert name in out


def test_gold_without_arguments_prints_usage_and_exits_2(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["gold"]) == 2
    assert "guide-import" in capsys.readouterr().out


@pytest.mark.parametrize("cmd", ["ppls", "labels", "segment", "match", "package", "audio", "refresh"])
def test_unimplemented_subcommands_exit_2(cmd: str) -> None:
    assert cli.main([cmd]) == 2


def test_no_subcommand_exits_2() -> None:
    assert cli.main([]) == 2
