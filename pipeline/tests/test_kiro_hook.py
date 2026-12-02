"""Tests for the Kiro hook checks (task 0.1.5/0.1.6 support). Requirements: 17.1, 17.2, 1.7.

These tests use synthetic inputs only to exercise the *checks themselves*. The synthetic guide entries
below carry English-only placeholder text, never real or invented Spanish safety wording.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import kiro_checks as kc  # noqa: E402

HOOKS_DIR = ROOT / ".kiro" / "hooks"


# ----------------------------------------------------------------------------- guide provenance
def _entry(eid: str = "STGPL2-6.1-001", status: str = "NEEDS_MANUAL", **over: object) -> dict:
    en, es = "placeholder english", "placeholder second language"  # not real safety text
    e = {
        "entryId": eid, "section": "6.1", "page": 9, "en": en, "es": es,
        "enSha256": kc.entry_side_sha(en), "esSha256": kc.entry_side_sha(es),
        "verification": {"status": status, "verifiedBy": None, "verifiedAt": None},
    }
    e.update(over)
    return e


@pytest.fixture()
def guide_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(kc, "GUIDE_DIR", tmp_path)
    return tmp_path


def _write(guide_dir: Path, entries: list[dict]) -> None:
    (guide_dir / "entries.json").write_text(json.dumps({"entries": entries}), encoding="utf-8")


def test_provenance_nothing_to_check_is_not_a_pass(guide_dir: Path) -> None:
    ok, msgs = kc.guide_provenance()
    assert ok and msgs[0].startswith(kc.NOTHING)


def test_provenance_accepts_consistent_entries(guide_dir: Path) -> None:
    _write(guide_dir, [_entry()])
    ok, msgs = kc.guide_provenance()
    assert ok, msgs


def test_provenance_rejects_verified_without_human_record(guide_dir: Path) -> None:
    _write(guide_dir, [_entry(status="VERIFIED")])
    ok, msgs = kc.guide_provenance()
    assert not ok and any("verifiedBy" in m for m in msgs)


def test_provenance_accepts_verified_with_record(guide_dir: Path) -> None:
    e = _entry(status="VERIFIED")
    e["verification"].update(verifiedBy="ES-reviewer", verifiedAt="2026-01-01")
    _write(guide_dir, [e])
    ok, msgs = kc.guide_provenance()
    assert ok, msgs


def test_provenance_detects_altered_second_language_text(guide_dir: Path) -> None:
    _write(guide_dir, [_entry(es="altered after hashing")])
    ok, msgs = kc.guide_provenance()
    assert not ok and any("esSha256" in m for m in msgs)


def test_provenance_detects_duplicate_ids_and_bad_status(guide_dir: Path) -> None:
    bad = _entry(status="APPROVED")
    _write(guide_dir, [_entry(), _entry(), bad])
    ok, msgs = kc.guide_provenance()
    assert not ok
    assert any("duplicate" in m for m in msgs) and any("not in" in m for m in msgs)


def test_provenance_template_verified_needs_approval(guide_dir: Path) -> None:
    _write(guide_dir, [_entry()])
    (guide_dir / "templates.json").write_text(json.dumps({"templates": [{"templateId": "T1", "templateVerified": True}]}))
    ok, msgs = kc.guide_provenance()
    assert not ok and any("approvedBy" in m for m in msgs)


# ----------------------------------------------------------------------------- Spanish literal guard
def test_spanish_guard_flags_accented_literal(tmp_path: Path) -> None:
    f = tmp_path / "a.py"
    # ev-allow-spanish: neutral non-safety probe sentence to exercise the guard itself
    f.write_text('X = "¿Dónde está la biblioteca?"\n', encoding="utf-8")
    ok, msgs = kc.spanish_literal_guard([f])
    assert not ok and any("a.py:1" in m for m in msgs)


def test_spanish_guard_flags_unaccented_multiword_literal(tmp_path: Path) -> None:
    f = tmp_path / "b.py"
    # ev-allow-spanish: neutral non-safety probe sentence to exercise the guard itself
    f.write_text('X = "el gato come la comida para los perros"\n', encoding="utf-8")
    ok, _ = kc.spanish_literal_guard([f])
    assert not ok


def test_spanish_guard_ignores_english(tmp_path: Path) -> None:
    f = tmp_path / "c.py"
    f.write_text('X = "Do not give anything by mouth to an unconscious person. No, use the product."\n', encoding="utf-8")
    ok, msgs = kc.spanish_literal_guard([f])
    assert ok, msgs


def test_spanish_guard_pragma_allows_line(tmp_path: Path) -> None:
    f = tmp_path / "d.py"
    # ev-allow-spanish: neutral non-safety probe word to exercise the pragma
    f.write_text('# ev-allow-spanish: lexicon for checks\nX = "canción"\n', encoding="utf-8")
    ok, msgs = kc.spanish_literal_guard([f])
    assert ok, msgs


def test_spanish_guard_allows_the_exact_unmatched_notice(tmp_path: Path) -> None:
    f = tmp_path / "e.ts"
    f.write_text(f'export const N = "{kc.UNMATCHED_NOTICE}";\n', encoding="utf-8")
    ok, msgs = kc.spanish_literal_guard([f])
    assert ok, msgs


def test_spanish_guard_flags_ts_literal(tmp_path: Path) -> None:
    f = tmp_path / "f.tsx"
    # ev-allow-spanish: neutral non-safety probe sentence to exercise the guard itself
    f.write_text("const x = 'La casa de los amigos con el perro';\n", encoding="utf-8")
    ok, _ = kc.spanish_literal_guard([f])
    assert not ok


# ----------------------------------------------------------------------------- G1 gate and results integrity
@pytest.fixture()
def g1_results(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    p = tmp_path / "g1-results.json"
    monkeypatch.setattr(kc, "G1_RESULTS", p)
    monkeypatch.setattr(kc, "G1_AUDIT", tmp_path / "audit.jsonl")
    monkeypatch.setattr(kc, "G1_GOLD_DIR", tmp_path / "gold")
    return p


def _results(decision: str, coverage: float = 0.7, crit: int = 0, neg: int = 0) -> dict:
    return {
        "decision": decision, "runId": "r", "corpusManifestSha256": "a", "goldSha256": "b",
        "engineVersion": "1", "corpusVersion": "1",
        "metrics": {"coverage": coverage, "criticalErrors": crit, "negationErrors": neg},
    }


def test_gate_allows_independent_infrastructure_without_g1_pass(g1_results: Path) -> None:
    for task in ("1.1 Alias map", "3.4 Product screen", "4.2 PackageStore", "P5 TypeScript worker migration"):
        code, msgs = kc.g1_gate({"task": {"id": task}})
        assert code == 0 and "does not imply G1 PASS" in msgs[0], task


def test_gate_blocks_guide_worker_publication_without_pass(g1_results: Path) -> None:
    code, msgs = kc.g1_gate({"task": {"id": "P4 capability:guide-release publish Guide-derived worker content"}})
    assert code == 2 and "BLOCKED" in msgs[0] and "60%" in msgs[0]


def test_gate_no_go_stops_guide_capability_but_not_independent_infrastructure(g1_results: Path) -> None:
    g1_results.write_text(json.dumps(_results("NO_GO", crit=1)))
    code, _ = kc.g1_gate({"taskId": "P4 Guide matcher release"})
    assert code == 2
    code, msgs = kc.g1_gate({"taskId": "P2 EPA label download"})
    assert code == 0 and "does not imply G1 PASS" in msgs[0]


def test_gate_allows_guide_publication_only_when_pass(g1_results: Path) -> None:
    g1_results.write_text(json.dumps(_results("PASS")))
    code, msgs = kc.g1_gate({"task": {"id": "capability:guide-release worker publication"}})
    assert code == 0 and "G1='PASS'" in msgs[0]


def test_gate_unrecognised_payload_is_reported_not_silently_passed(g1_results: Path) -> None:
    code, msgs = kc.g1_gate({"something": "else"})
    assert code == 0 and msgs[0].startswith("GATE_NOT_ENFORCED") and "blocks Guide-derived worker Spanish" in msgs[0]


def test_results_integrity_nothing_when_missing(g1_results: Path) -> None:
    ok, msgs = kc.g1_results_integrity()
    assert ok and msgs[0].startswith(kc.NOTHING)


def test_results_integrity_accepts_incomplete_run_without_gold_or_coverage(g1_results: Path) -> None:
    r = _results("INCOMPLETE")
    r["goldSha256"] = None
    r["metrics"]["coverage"] = None
    g1_results.write_text(json.dumps(r))
    ok, msgs = kc.g1_results_integrity()
    assert ok, msgs


def test_results_integrity_still_requires_gold_hash_for_pass_and_no_go(g1_results: Path) -> None:
    for decision in ("PASS", "NO_GO"):
        r = _results(decision, crit=1 if decision == "NO_GO" else 0)
        r["goldSha256"] = None
        g1_results.write_text(json.dumps(r))
        ok, msgs = kc.g1_results_integrity()
        assert not ok and any("goldSha256" in m for m in msgs), decision


def test_results_integrity_pass_requires_zero_errors_and_audit(g1_results: Path) -> None:
    g1_results.write_text(json.dumps(_results("PASS", crit=1)))
    ok, msgs = kc.g1_results_integrity()
    assert not ok and any("must be NO_GO" in m for m in msgs)


def test_results_integrity_pass_requires_audit_and_gold(g1_results: Path) -> None:
    g1_results.write_text(json.dumps(_results("PASS")))
    ok, msgs = kc.g1_results_integrity()
    assert not ok and any("audit" in m for m in msgs) and any("gold" in m for m in msgs)


def test_results_integrity_pass_requires_coverage_threshold(g1_results: Path, tmp_path: Path) -> None:
    (tmp_path / "audit.jsonl").write_text("{}\n")
    (tmp_path / "gold").mkdir()
    (tmp_path / "gold" / "x.jsonl").write_text("{}\n")
    g1_results.write_text(json.dumps(_results("PASS", coverage=0.59)))
    ok, msgs = kc.g1_results_integrity()
    assert not ok and any("0.60" in m for m in msgs)


def test_results_integrity_consistent_pass(g1_results: Path, tmp_path: Path) -> None:
    (tmp_path / "audit.jsonl").write_text("{}\n")
    (tmp_path / "gold").mkdir()
    (tmp_path / "gold" / "x.jsonl").write_text("{}\n")
    g1_results.write_text(json.dumps(_results("PASS", coverage=0.6)))
    ok, msgs = kc.g1_results_integrity()
    assert ok, msgs


# ----------------------------------------------------------------------------- negation check regression
def _tmp_project(tmp_path: Path, body: str) -> Path:
    (tmp_path / "pipeline" / "tests").mkdir(parents=True)
    (tmp_path / "pipeline" / "tests" / "test_x.py").write_text(body, encoding="utf-8")
    return tmp_path


def test_negation_check_fails_when_only_unmarked_tests_have_negation_in_the_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regression: an earlier `-k negation` selection was satisfied by an unrelated test whose id contained 'negation'."""
    proj = _tmp_project(tmp_path, "def test_negation_name_only():\n    assert True\n")
    monkeypatch.setattr(kc, "ROOT", proj)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p no:pytest_ethereum -p no:cacheprovider")
    ok, msgs = kc.negation_tests()
    assert not ok and msgs[0].startswith("NEGATION_TESTS_MISSING")


def test_negation_check_passes_only_with_a_marked_test(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    body = "import pytest\n\n@pytest.mark.negation\ndef test_marked():\n    assert True\n"
    proj = _tmp_project(tmp_path, body)
    monkeypatch.setattr(kc, "ROOT", proj)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p no:pytest_ethereum -p no:cacheprovider")
    ok, msgs = kc.negation_tests()
    assert ok, msgs


def test_negation_check_fails_when_a_marked_test_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    body = "import pytest\n\n@pytest.mark.negation\ndef test_marked():\n    assert False\n"
    proj = _tmp_project(tmp_path, body)
    monkeypatch.setattr(kc, "ROOT", proj)
    monkeypatch.setenv("PYTEST_ADDOPTS", "-p no:pytest_ethereum -p no:cacheprovider")
    ok, _ = kc.negation_tests()
    assert not ok


# ----------------------------------------------------------------------------- hook files and .kiro structure
def _hooks() -> list[tuple[str, dict]]:
    out = []
    for p in sorted(HOOKS_DIR.glob("*.json")):
        for h in json.loads(p.read_text(encoding="utf-8"))["hooks"]:
            out.append((p.name, h))
    return out


def test_every_hook_file_has_documented_shape() -> None:
    hooks = _hooks()
    assert hooks, "no hooks found"
    for fname, h in hooks:
        assert h["trigger"] in kc.HOOK_TRIGGERS, (fname, h["name"])
        assert h["action"]["type"] in {"command", "agent"}
        assert h["action"]["command"].startswith("python scripts/kiro_hook.py ")


@pytest.mark.parametrize(
    ("hook", "should_match", "should_not_match"),
    [
        ("engine-tests-on-save", ["pipeline\\ev_pipeline\\match\\engine.py", "pipeline/ev_pipeline/guide/index.py", "pipeline/tests/test_x.py"],
         ["README.md", "app/src/a.ts", "pipeline/ev_pipeline/ppls/client.py"]),
        ("negation-safety-on-save", ["pipeline\\ev_pipeline\\match\\normalize.py", "pipeline/ev_pipeline/match/engine.py"],
         ["pipeline/ev_pipeline/guide/index.py", "pipeline/tests/test_x.py"]),
        ("guide-provenance-on-save", ["data/guide/STGPL-2e-2024-12/entries.json", "data\\guide\\x\\verification.json"],
         ["data/products/a.json", "docs/x.json"]),
        ("spanish-literal-guard-on-save", ["app/src/a.tsx", "pipeline\\ev_pipeline\\match\\a.py", "scripts/x.py"],
         ["docs/a.md", "data/guide/x/entries.json"]),
        ("g1-results-integrity-on-save", ["benchmark/g1/results/g1-results.json", "benchmark\\g1\\audit\\audit.jsonl"],
         ["benchmark/g1/gold/a.jsonl", "benchmark/g1/corpus/manifest.json"]),
    ],
)
def test_save_hook_matchers_select_intended_paths(hook: str, should_match: list[str], should_not_match: list[str]) -> None:
    h = next(h for _, h in _hooks() if h["name"] == hook)
    rx = re.compile(h["matcher"])
    for p in should_match:
        assert rx.search(p), f"{hook} should match {p}"
    for p in should_not_match:
        assert not rx.search(p), f"{hook} should not match {p}"


def test_expensive_checks_are_not_save_hooks() -> None:
    save = {h["action"]["command"] for _, h in _hooks() if h["trigger"] == "PostFileSave"}
    assert not any("g1-regression" in c or "task-complete" in c for c in save)


def test_save_hooks_never_run_the_full_suite_but_task_completion_does() -> None:
    """Save hooks stay lightweight (collection only); the full suite stays in after-task-checks."""
    save = {h["action"]["command"] for _, h in _hooks() if h["trigger"] == "PostFileSave"}
    assert not any(c.endswith(" tests-engine") for c in save)
    after = {h["action"]["command"] for _, h in _hooks() if h["trigger"] == "PostTaskExec"}
    assert any(c.endswith(" task-complete") for c in after)


def test_tests_on_save_collects_only_the_saved_test_module(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
        calls.append(cmd)
        return 0, "collected"

    monkeypatch.setattr(kc, "_run", fake_run)
    ok, _ = kc.tests_on_save(str(ROOT / "pipeline" / "tests" / "test_kiro_hook.py"))
    assert ok and "--collect-only" in calls[0] and calls[0][3] == "pipeline/tests/test_kiro_hook.py"
    ok, _ = kc.tests_on_save(str(ROOT / "pipeline" / "ev_pipeline" / "match" / "engine.py"))
    assert ok and "--collect-only" in calls[1] and calls[1][3] == "pipeline/tests"
    ok, _ = kc.tests_on_save(None)
    assert ok and calls[2][3] == "pipeline/tests"


def test_gate_hook_uses_pretaskexec_and_command() -> None:
    gate = next(h for _, h in _hooks() if h["name"] == "g1-gate-before-task")
    assert gate["trigger"] == "PreTaskExec" and gate["action"]["command"].endswith(" gate")


def test_kiro_config_structure_is_valid() -> None:
    ok, msgs = kc.kiro_config()
    assert ok, msgs


def test_dispatcher_subcommands_cover_all_hook_commands() -> None:
    import kiro_hook

    for _, h in _hooks():
        sub = h["action"]["command"].split()[-1]
        assert sub in kiro_hook.SUBCOMMANDS
