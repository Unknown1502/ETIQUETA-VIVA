"""Dispatcher for Kiro hook commands (.kiro/hooks/*.json call: python scripts/kiro_hook.py <subcommand>).

Contract:
- Reads the hook event JSON from STDIN if present (never required).
- Appends {ts, hook, result, exit} to docs/kiro-evidence/hook-runs.log. `result` is one of
  pass | fail | skipped | blocked. `skipped` means nothing was checked; it is never reported as a pass.
- Saves the first STDIN payload seen per hook to docs/kiro-evidence/payloads/<hook>.json, so
  undocumented payload formats can be inspected instead of guessed.
- Exit codes: 0 ok/skipped, 1 check failed, 2 block (PreTaskExec only), >2 unexpected error.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kiro_checks as kc  # noqa: E402

ROOT = kc.ROOT
EVIDENCE = ROOT / "docs" / "kiro-evidence"
LOG = EVIDENCE / "hook-runs.log"
STOP_COUNTER = EVIDENCE / ".stop-block-counter"
MAX_CONSECUTIVE_STOP_BLOCKS = 2


def read_payload() -> Any:
    if sys.stdin is None or sys.stdin.isatty():
        return None
    try:
        raw = sys.stdin.read()
    except OSError:
        return None
    if not raw.strip():
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"_raw": raw[:2000]}


_STDIN_SEEN = False  # True when Kiro (or any caller) piped an event JSON; manual runs have none


def log_run(hook: str, result: str, code: int) -> None:
    """`stdin` distinguishes an event delivered by Kiro (true) from a manual command-line run (false)."""
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    line = json.dumps(
        {
            "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "hook": hook,
            "result": result,
            "exit": code,
            "stdin": _STDIN_SEEN,
        },
        sort_keys=True,
    )
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line + "\n")


def save_first_payload(hook: str, payload: Any) -> None:
    if payload is None:
        return
    d = EVIDENCE / "payloads"
    d.mkdir(parents=True, exist_ok=True)
    target = d / f"{hook}.json"
    if not target.exists():
        target.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    if hook == "gate":
        legacy = EVIDENCE / "pretask-payload.json"
        if not legacy.exists():
            legacy.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")


def _emit(messages: list[str], stream: Any = None) -> None:
    out = stream or sys.stdout
    for m in messages:
        out.write(m + "\n")


def _simple(name: str, check: Callable[[], kc.Result]) -> int:
    ok, msgs = check()
    skipped = any(m.startswith(kc.NOTHING) for m in msgs)
    _emit([f"[{name}] " + ("SKIPPED (nothing checked)" if ok and skipped else "PASS" if ok else "FAIL"), *msgs])
    code = 0 if ok else 1
    log_run(name, "skipped" if ok and skipped else "pass" if ok else "fail", code)
    return code


def cmd_tests_engine(_: Any) -> int:
    return _simple("tests-engine", kc.tests_engine)


def cmd_tests_on_save(payload: Any) -> int:
    saved = payload.get("file_path") if isinstance(payload, dict) else None
    return _simple("tests-on-save", lambda: kc.tests_on_save(saved if isinstance(saved, str) else None))


def cmd_negation(_: Any) -> int:
    return _simple("negation-check", kc.negation_tests)


def cmd_provenance(_: Any) -> int:
    return _simple("guide-provenance", kc.guide_provenance)


def cmd_spanish_guard(_: Any) -> int:
    return _simple("spanish-literal-guard", kc.spanish_literal_guard)


def cmd_results_integrity(_: Any) -> int:
    return _simple("g1-results-integrity", kc.g1_results_integrity)


def cmd_g1_regression(_: Any) -> int:
    return _simple("g1-regression", kc.g1_regression)


def cmd_gate(payload: Any) -> int:
    code, msgs = kc.g1_gate(payload)
    result = "blocked" if code == 2 else ("skipped" if msgs and msgs[0].startswith("GATE_NOT_ENFORCED") else "pass")
    _emit(msgs, sys.stderr if code == 2 else sys.stdout)
    log_run("gate", result, code)
    return code


def cmd_task_complete(_: Any) -> int:
    """After a task: run all tests, Spanish guard, forbidden constructs, G1 results integrity, config check."""
    checks: list[tuple[str, Callable[[], kc.Result]]] = [
        ("tests", kc.tests_engine),
        ("spanish-literal-guard", kc.spanish_literal_guard),
        ("forbidden-constructs", kc.forbidden_constructs),
        ("guide-provenance", kc.guide_provenance),
        ("g1-results-integrity", kc.g1_results_integrity),
        ("kiro-config", kc.kiro_config),
    ]
    failed = False
    lines: list[str] = []
    for name, fn in checks:
        ok, msgs = fn()
        skipped = any(m.startswith(kc.NOTHING) for m in msgs)
        lines.append(f"- {name}: " + ("SKIPPED" if ok and skipped else "PASS" if ok else "FAIL"))
        if not ok:
            failed = True
            lines += [f"    {m}" for m in msgs[:12]]
    _emit(["[task-completion-checks]", *lines])
    code = 1 if failed else 0
    log_run("task-completion-checks", "fail" if failed else "pass", code)
    return code


def cmd_stop_scan(_: Any) -> int:
    """Cheap end-of-turn scan. On failure, asks the agent to continue (bounded to avoid loops)."""
    problems: list[str] = []
    for name, fn in (("spanish-literal-guard", kc.spanish_literal_guard), ("forbidden-constructs", kc.forbidden_constructs)):
        ok, msgs = fn()
        if not ok:
            problems += [f"{name}: {m}" for m in msgs[1:8]]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    count = int(STOP_COUNTER.read_text().strip() or 0) if STOP_COUNTER.exists() else 0
    if problems and count < MAX_CONSECUTIVE_STOP_BLOCKS:
        STOP_COUNTER.write_text(str(count + 1))
        reason = "Safety scan found problems. Fix them, do not weaken the check:\n" + "\n".join(problems)
        sys.stdout.write(json.dumps({"decision": "block", "reason": reason}) + "\n")
        log_run("stop-safety-scan", "fail", 0)
        return 0
    if problems:
        sys.stderr.write("Safety scan still failing after repeated attempts; stopping to avoid a loop:\n" + "\n".join(problems) + "\n")
        STOP_COUNTER.write_text("0")
        log_run("stop-safety-scan", "fail", 1)
        return 1
    STOP_COUNTER.write_text("0")
    log_run("stop-safety-scan", "pass", 0)
    return 0


def cmd_config(_: Any) -> int:
    return _simple("kiro-config", kc.kiro_config)


SUBCOMMANDS: dict[str, Callable[[Any], int]] = {
    "tests-engine": cmd_tests_engine,
    "tests-on-save": cmd_tests_on_save,
    "negation": cmd_negation,
    "provenance": cmd_provenance,
    "spanish-guard": cmd_spanish_guard,
    "results-integrity": cmd_results_integrity,
    "g1-regression": cmd_g1_regression,
    "gate": cmd_gate,
    "task-complete": cmd_task_complete,
    "stop-scan": cmd_stop_scan,
    "config": cmd_config,
}


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[1] not in SUBCOMMANDS:
        sys.stderr.write(f"usage: kiro_hook.py {{{'|'.join(sorted(SUBCOMMANDS))}}}\n")
        return 64
    global _STDIN_SEEN  # noqa: PLW0603
    name = argv[1]
    payload = read_payload()
    _STDIN_SEEN = payload is not None
    save_first_payload(name, payload)
    try:
        return SUBCOMMANDS[name](payload)
    except Exception as exc:  # noqa: BLE001 - a crashing hook must be visible, never reported as pass
        sys.stderr.write(f"[{name}] hook crashed: {exc!r}\n")
        log_run(name, "error", 70)
        return 70


if __name__ == "__main__":
    sys.exit(main(sys.argv))
