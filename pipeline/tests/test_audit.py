"""Human audit workflow (docs/16 §6). Synthetic accepted matches; the 'Spanish' is an opaque placeholder token."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
sys.path.insert(0, str(G1))
import audit as AU  # noqa: E402
import metrics as M  # noqa: E402

RUN = "run-aaaa"


def match(i: int) -> dict:
    return {"statementIds": [f"L:p2:s{i}"], "status": "MATCHED_EXACT", "esText": f"es-token-{i}", "esSha256": f"h{i}", "entryRefs": ["E-1"], "guards": {}, "reason": None,
            "audit": {"labelFileId": "L", "labelSha256": "x", "page": 2, "bbox": [1, 2, 3, 4], "sourceText": f"English source {i}.", "guide": {"entryId": "E-1"}}}


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    (tmp_path / "results").mkdir()
    (tmp_path / "audit").mkdir()
    (tmp_path / "results" / "accepted-matches.json").write_text(json.dumps({"runId": RUN, "matches": {"L": [match(1), match(2), match(3)]}}), encoding="utf-8")
    ge = tmp_path / "entries.json"
    ge.write_text(json.dumps({"entries": [{"entryId": "E-1", "section": "6.5.3", "page": 13, "en": "English source.", "es": "es-token"}]}), encoding="utf-8")
    monkeypatch.setattr(AU, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(AU, "AUDIT_DIR", tmp_path / "audit")
    monkeypatch.setattr(AU, "GUIDE_ENTRIES", ge)
    return tmp_path


def sheet(env: Path) -> Path:
    return env / "audit" / "audit-worksheet.csv"


def fill(env: Path, edits: dict[int, dict[str, str]]) -> None:
    rows = list(csv.DictReader(sheet(env).open(encoding="utf-8-sig")))
    for i, r in enumerate(rows, 1):
        r.update(edits.get(i, {}))
    with sheet(env).open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, AU.FIELDS)
        w.writeheader()
        w.writerows(rows)


OK = {"verdict": "CORRECT", "auditor_role": "auditor", "audited_on": "2026-04-01", "auditor_is_matcher_author": "NO"}


def test_export_lists_every_accepted_match_with_blank_verdicts(env) -> None:
    assert AU.export() == 0
    rows = list(csv.DictReader(sheet(env).open(encoding="utf-8-sig")))
    assert len(rows) == 3 and all(r["verdict"] == "" and r["run_id"] == RUN for r in rows)
    assert rows[0]["english_source"] == "English source 1." and rows[0]["guide_spanish_shown"] == "es-token-1" and rows[0]["pdf_page"] == "2"


def test_export_refuses_to_overwrite_recorded_verdicts(env) -> None:
    AU.export()
    fill(env, {1: OK})
    before = sheet(env).read_bytes()
    assert AU.export() == 1 and sheet(env).read_bytes() == before


def test_import_writes_only_filled_rows_and_partial_audit_leaves_the_run_incomplete(env) -> None:
    AU.export()
    fill(env, {1: OK, 2: OK})
    assert AU.import_audit() == 0
    lines = [json.loads(x) for x in (env / "audit" / "audit.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2
    audit = {(x["labelFileId"], x["statementId"]): x for x in lines}
    pl = {"L": {"goldEligible": 3, "matchedCorrect": 3, "ceilingCount": 3, "extractionRecovered": 3, "accepted": 3, "acceptedCorrect": 3}}
    out = M.aggregate(pl, {"L": {}}, audit, {"L": [("L:p2:s1",), ("L:p2:s2",), ("L:p2:s3",)]}, {"L"}, {"L"}, True)
    assert out["auditComplete"] is False and out["decision"] == "INCOMPLETE"


def test_full_audit_with_no_errors_completes_the_audit(env) -> None:
    AU.export()
    fill(env, {1: OK, 2: OK, 3: OK})
    assert AU.import_audit() == 0
    audit = {(x["labelFileId"], x["statementId"]): x for x in (json.loads(l) for l in (env / "audit" / "audit.jsonl").read_text(encoding="utf-8").splitlines())}
    pl = {"L": {"goldEligible": 3, "matchedCorrect": 3, "ceilingCount": 3, "extractionRecovered": 3, "accepted": 3, "acceptedCorrect": 3}}
    out = M.aggregate(pl, {"L": {}}, audit, {"L": [("L:p2:s1",), ("L:p2:s2",), ("L:p2:s3",)]}, {"L"}, {"L"}, True)
    assert out["auditComplete"] is True and out["metrics"]["criticalErrors"] == 0


@pytest.mark.negation
def test_negation_verdict_flows_into_the_negation_error_count(env) -> None:
    AU.export()
    fill(env, {1: OK, 2: OK, 3: {**OK, "verdict": "CRITICAL_ERROR", "reason": "negation"}})
    assert AU.import_audit() == 0
    audit = {(x["labelFileId"], x["statementId"]): x for x in (json.loads(l) for l in (env / "audit" / "audit.jsonl").read_text(encoding="utf-8").splitlines())}
    pl = {"L": {"goldEligible": 3, "matchedCorrect": 3, "ceilingCount": 3, "extractionRecovered": 3, "accepted": 3, "acceptedCorrect": 3}}
    out = M.aggregate(pl, {"L": {}}, audit, {"L": [("L:p2:s1",), ("L:p2:s2",), ("L:p2:s3",)]}, {"L"}, {"L"}, True)
    assert out["decision"] == "NO_GO" and out["metrics"]["negationErrors"] == 1


@pytest.mark.parametrize(
    "edit",
    [
        {**OK, "verdict": "MAYBE"},
        {**OK, "verdict": "CRITICAL_ERROR", "reason": ""},
        {**OK, "verdict": "CRITICAL_ERROR", "reason": "vibes"},
        {**OK, "auditor_role": "matcher-author"},
        {**OK, "audited_on": "today"},
        {**OK, "auditor_is_matcher_author": "YES"},
        {**OK, "auditor_is_matcher_author": ""},
        {**OK, "run_id": "run-old"},
        {**OK, "match_sha16": "0000000000000000"},
    ],
)
def test_import_refuses_invalid_or_stale_rows_and_writes_nothing(env, edit: dict) -> None:
    AU.export()
    fill(env, {1: edit, 2: OK})
    assert AU.import_audit() == 1
    assert not (env / "audit" / "audit.jsonl").exists()
