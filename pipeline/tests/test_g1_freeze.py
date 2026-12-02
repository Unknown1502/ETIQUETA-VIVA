"""Corpus freeze and integrity check (task 0.3, user requirement 1). Synthetic mini-corpora plus the real frozen corpus."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
sys.path.insert(0, str(G1))
import freeze as F  # noqa: E402
from ev_pipeline.util import sha256_bytes  # noqa: E402


def make_corpus(root: Path, n: int = 20) -> Path:
    c = root / "corpus"
    (c / "pdfs").mkdir(parents=True)
    (c / "ppls").mkdir()
    (c / "sources").mkdir()
    (c / "sources" / "rups-rpt-2025-03.pdf").write_bytes(b"%PDF-1.4 rup source")
    labels, rows = [], []
    for i in range(n):
        lid = f"{100 + i:06d}-{i + 1:05d}-20250101"
        reg = f"{100 + i}-{i + 1}"
        pdf = f"%PDF-1.4 synthetic label {i}".encode()
        (c / "pdfs" / f"{lid}.pdf").write_bytes(pdf)
        raw = json.dumps({"items": [{"eparegno": reg, "pdffiles": [{"pdffile": f"{lid}.pdf"}]}]}).encode()
        (c / "ppls" / f"{reg}.json").write_bytes(raw)
        labels.append({"labelFileId": lid, "queryRegNo": reg, "productId": reg, "labelRegNo": reg, "acceptedDate": "2025-01-01",
                       "pages": 3, "registrant": f"R{i}", "signalWordOnLabel": "WARNING", "sha256": sha256_bytes(pdf), "bytes": len(pdf)})
        rows.append(f"| {i + 1} | {reg} | ACCEPT | {lid} |")
    rows.append(f"| {n + 1} | 1-1 | SKIP | status Inactive |")
    (c / "manifest.json").write_text(json.dumps({"seed": 20261126, "createdAt": "2026-01-01T00:00:00+00:00", "constraints": {}, "labels": labels,
                                                  "sourceList": {"sha256": sha256_bytes(b"%PDF-1.4 rup source"), "candidates": 5}}), encoding="utf-8")
    (c / "selection-log.md").write_text("| # | Reg. No. | Result | Detail |\n|---|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return c


def test_parse_selection_log_extracts_accepts_and_skips_with_reasons() -> None:
    rows = F.parse_selection_log("| 1 | 100-1295 | ACCEPT | x; y |\n| 3 | 89168-79 | SKIP | no header found |\nnoise\n")
    assert [(r["order"], r["queryRegNo"], r["result"]) for r in rows] == [(1, "100-1295", "ACCEPT"), (3, "89168-79", "SKIP")]
    assert rows[1]["detail"] == "no header found"


def test_freeze_then_check_is_clean_and_records_urls_hashes_and_skips(tmp_path: Path) -> None:
    c = make_corpus(tmp_path)
    F.freeze(c)
    assert F.check(c) == []
    doc = json.loads((c / "FROZEN.json").read_text(encoding="utf-8"))
    assert len(doc["labels"]) == 20 and len(doc["skipped"]) == 1 and doc["skipped"][0]["detail"] == "status Inactive"
    first = doc["labels"][0]
    assert first["sourceUrl"].endswith(first["pdffile"]) and first["sourceUrl"].startswith("https://www3.epa.gov/pesticides/chem_search/ppls/")
    assert first["pdfSha256"] and first["pplsUrl"].startswith("https://ordspub.epa.gov/ords/pesticides/cswu/ppls/")
    assert first["signalWordHumanVerified"] is False


def test_freeze_refuses_to_overwrite(tmp_path: Path) -> None:
    c = make_corpus(tmp_path)
    F.freeze(c)
    with pytest.raises(SystemExit):
        F.freeze(c)


@pytest.mark.parametrize(
    ("mutate", "expect"),
    [
        (lambda c: next((c / "pdfs").glob("*.pdf")).write_bytes(b"%PDF-1.4 tampered"), "PDF hash/size changed"),
        (lambda c: (c / "pdfs" / "999999-99999-20250101.pdf").write_bytes(b"%PDF extra"), "unlisted files"),
        (lambda c: next((c / "pdfs").glob("*.pdf")).unlink(), "PDF missing"),
        (lambda c: (c / "manifest.json").write_text("{}", encoding="utf-8"), "manifest.json changed"),
        (lambda c: (c / "selection-log.md").write_text("edited", encoding="utf-8"), "selection-log.md changed"),
        (lambda c: next((c / "ppls").glob("*.json")).write_text("{}", encoding="utf-8"), "raw PPLS response missing or changed"),
        (lambda c: (c / "sources" / "rups-rpt-2025-03.pdf").write_bytes(b"x"), "RUP source list"),
    ],
)
def test_check_detects_tampering(tmp_path: Path, mutate, expect: str) -> None:
    c = make_corpus(tmp_path)
    F.freeze(c)
    mutate(c)
    assert any(expect in p for p in F.check(c)), F.check(c)


def test_check_detects_edited_freeze_record(tmp_path: Path) -> None:
    c = make_corpus(tmp_path)
    F.freeze(c)
    doc = json.loads((c / "FROZEN.json").read_text(encoding="utf-8"))
    doc["labels"][0]["acceptedDate"] = "1999-01-01"
    (c / "FROZEN.json").write_text(json.dumps(doc), encoding="utf-8")
    probs = F.check(c)
    assert any("FROZEN.sha256" in p for p in probs)


def test_unfrozen_corpus_is_reported(tmp_path: Path) -> None:
    c = make_corpus(tmp_path)
    assert F.check(c) == ["corpus has not been frozen (FROZEN.json missing)"]


# --------------------------------------------------------------------------- the real corpus
REAL = G1 / "corpus"


@pytest.mark.skipif(not (REAL / "FROZEN.json").exists(), reason="real corpus not frozen yet")
def test_real_corpus_is_frozen_and_intact() -> None:
    assert F.check(REAL) == []


@pytest.mark.skipif(not (REAL / "FROZEN.json").exists(), reason="real corpus not frozen yet")
def test_real_corpus_seeded_order_is_reproducible_from_the_stored_rup_report() -> None:
    assert F.check(REAL, verify_seed=True) == []


@pytest.mark.skipif(not (REAL / "FROZEN.json").exists(), reason="real corpus not frozen yet")
def test_real_corpus_freeze_record_content() -> None:
    doc = json.loads((REAL / "FROZEN.json").read_text(encoding="utf-8"))
    assert doc["seed"] == 20261126 and len(doc["labels"]) == 20 and doc["skipped"]
    assert {"000100-01295-20250703", "089432-00001-20250821"} <= {l["labelFileId"] for l in doc["labels"]}
    assert all(l["sourceUrl"].endswith(".pdf") and l["acceptedDate"] and l["labelRegNo"] for l in doc["labels"])
