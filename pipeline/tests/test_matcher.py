"""Matcher unit and property tests: UT-MATCH, PBT-MATCH-01..05 (task 0.8). Requirements: 6.1-6.9, 7.1 (SAFE-001, 006-011).

Fixtures are synthetic entries whose 'Spanish' side is an opaque placeholder token, never real or invented Spanish
(steering rule A). Guide-corpus-dependent tests load from data/guide/ and skip when no entry is VERIFIED.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ev_pipeline.match.engine import MATCHED, Stmt, match_all, run_guards
from ev_pipeline.match.index import EntryRef, build_index
from ev_pipeline.segment.statements import split_sentences

GUIDE = Path(__file__).resolve().parents[2] / "data" / "guide" / "STGPL-2e-2024-12"


def entry(eid: str, en: str, es: str, verified: bool = True, pairing: str = "POSITIONAL_OK", section: str = "6.5.3") -> dict:
    return {
        "entryId": eid, "section": section, "page": 13, "en": en, "es": es, "esSha256": "h:" + es, "isTemplate": False,
        "pairing": pairing, "verification": {"status": "VERIFIED" if verified else "NEEDS_MANUAL"},
    }


def stmt(i: int, text: str, section: str = "FIRST_AID", route: str | None = None, block: int = 1, role: str = "STATEMENT") -> Stmt:
    return Stmt(f"s{i}", 1, (0, 0, 1, 1), section, 1, block, role, text, route)


def run(entries: list[dict], stmts: list[Stmt], hypothetical: bool = False):
    idx = build_index(entries, hypothetical=hypothetical, sentence_split=split_sentences)
    return match_all(stmts, idx, "L1", "sha", "c1", split_sentences)


E1 = entry("STGPL2-6.5.3-007", "Do not give anything by mouth to an unconscious person.", "ES-TOKEN-1")


def test_UT_MATCH_01_exact_match_returns_entry_spanish_verbatim_and_full_audit() -> None:
    (r,) = run([E1], [stmt(1, "Do not give anything by mouth to an unconscious person.")])
    assert r.status == "MATCHED_EXACT" and r.es_text == "ES-TOKEN-1"
    assert r.audit and r.audit["guide"]["entryId"] == "STGPL2-6.5.3-007" and r.audit["labelSha256"] == "sha"
    assert set(r.audit) >= {"labelFileId", "labelSha256", "page", "bbox", "sourceText", "guide", "engine"}


def test_UT_MATCH_02_unverified_entries_never_match() -> None:
    (r,) = run([entry("X-1", "Move person to fresh air.", "ES", verified=False)], [stmt(1, "Move person to fresh air.")])
    assert r.status == "UNMATCHED_NO_ENTRY" and r.es_text is None


def test_UT_MATCH_03_no_spanish_on_unmatched_statuses() -> None:
    results = run([E1], [stmt(1, "Something unrelated entirely."), stmt(2, "Do not give anything by mouth to an unconscious person. Extra words here.")])
    for r in results:
        assert r.status not in MATCHED and r.es_text is None and r.audit is None


def test_UT_MATCH_04_ambiguous_key_is_rejected() -> None:
    a = entry("A-1", "Wash with soap and water.", "ES-A")
    b = entry("B-1", "Wash with soap and water.", "ES-B")
    (r,) = run([a, b], [stmt(1, "Wash with soap and water.")])
    assert r.status == "UNMATCHED_AMBIGUOUS" and r.es_text is None


def test_UT_MATCH_05_same_spanish_duplicates_are_not_ambiguous() -> None:
    a = entry("A-1", "Wash with soap and water.", "ES-A")
    b = entry("B-1", "Wash with soap and water.", "ES-A")
    (r,) = run([a, b], [stmt(1, "Wash with soap and water.")])
    assert r.status == "MATCHED_EXACT" and r.es_text == "ES-A"


def test_UT_MATCH_06_out_of_scope_sections_are_not_matched() -> None:
    e = entry("A-1", "Do not enter.", "ES-A")
    (r,) = run([e], [stmt(1, "Do not enter.", section="AG_USE")])
    assert r.status == "OUT_OF_GUIDE_SCOPE" and r.es_text is None


def test_span_match_requires_full_entry_in_one_block() -> None:
    e = entry("S-1", "Discard clothing that is drenched. DO NOT reuse them.", "ES-S")
    same = run([e], [stmt(1, "Discard clothing that is drenched."), stmt(2, "DO NOT reuse them.")])
    assert [r.status for r in same] == ["MATCHED_EXACT_SPAN"] and same[0].statement_ids == ("s1", "s2")
    split = run([e], [stmt(1, "Discard clothing that is drenched.", block=1), stmt(2, "DO NOT reuse them.", block=2)])
    assert all(r.status not in MATCHED for r in split)


def test_UT_ROUTE_01_route_conflict_rejects() -> None:
    e = entry("R-1", "If swallowed: Call a doctor.", "ES-R")
    (ok,) = run([e], [stmt(1, "If swallowed: Call a doctor.", route="SWALLOWED")])
    (bad,) = run([e], [stmt(1, "If swallowed: Call a doctor.", route="EYES")])
    assert ok.status == "MATCHED_EXACT" and bad.status == "UNMATCHED_GUARD_FAILED" and bad.guards["G-ROUTE"] == "fail"


def test_hypothetical_mode_never_emits_spanish() -> None:
    results = run([entry("A-1", "Move person to fresh air.", "ES-A", verified=False)], [stmt(1, "Move person to fresh air.")], hypothetical=True)
    assert results[0].status == "HYPOTHETICAL_EXACT"
    assert all(r.es_text is None and r.audit is None for r in results)


def test_hypothetical_mode_skips_flagged_pairings() -> None:
    results = run([entry("A-1", "Move person to fresh air.", "ES-A", verified=False, pairing="FLAGGED")], [stmt(1, "Move person to fresh air.")], hypothetical=True)
    assert results[0].status == "UNMATCHED_NO_ENTRY"


# --------------------------------------------------------------------------- property tests
WORDS = ["Rinse", "skin", "with", "plenty", "of", "water", "for", "15-20", "minutes", "Call", "a", "doctor", "immediately", "oz", "3", "5"]
base = st.lists(st.sampled_from(WORDS), min_size=3, max_size=10).map(lambda w: " ".join(w) + ".")


@given(base)
@settings(max_examples=300)
def test_PBT_MATCH_01_provenance_every_matched_es_is_a_verified_entry_string(en: str) -> None:
    """PBT-MATCH-01. Validates: Requirements 4.3, 6.1, 7.5 (SAFE-001)."""
    e = entry("P-1", en, "ES-" + hashlib.sha256(en.encode()).hexdigest()[:8])
    allowed = {e["es"]}
    for r in run([e], [stmt(1, en), stmt(2, en + " More."), stmt(3, "Unrelated words here.")]):
        if r.status in MATCHED:
            assert r.es_text in allowed
        else:
            assert r.es_text is None


@pytest.mark.negation
@given(base)
@settings(max_examples=300)
def test_PBT_MATCH_02_negation_mutation_never_matches(en: str) -> None:
    """PBT-MATCH-02. Adding a negation to the statement never matches the entry. Validates: Requirement 6.5 (SAFE-006)."""
    e = entry("N-1", en, "ES-N")
    mutated = "Do not " + en[0].lower() + en[1:]
    (r,) = run([e], [stmt(1, mutated)])
    assert r.status not in MATCHED and r.es_text is None


@pytest.mark.negation
@given(base)
@settings(max_examples=300)
def test_PBT_MATCH_02b_negation_removal_never_matches(en: str) -> None:
    """Removing a negation present in the entry never matches. Validates: Requirement 6.5 (SAFE-006)."""
    neg_en = "Do not " + en[0].lower() + en[1:]
    e = entry("N-2", neg_en, "ES-N")
    (r,) = run([e], [stmt(1, en)])
    assert r.status not in MATCHED and r.es_text is None


@pytest.mark.negation
def test_guard_g_neg_rejects_even_when_other_guards_pass() -> None:
    ref = EntryRef("E", "6.5.3", 13, "Do not give any liquid.", "ES", "h", True, True)
    ok, g = run_guards("Give any liquid.", [ref], None, "FIRST_AID")
    assert not ok and g["G-NEG"] == "fail"


@given(base)
@settings(max_examples=300)
def test_PBT_MATCH_03_digit_mutation_never_matches(en: str) -> None:
    """PBT-MATCH-03. Changing any digit never matches the same entry. Validates: Requirement 6.5 (SAFE-007)."""
    if not any(c.isdigit() for c in en):
        return
    e = entry("D-1", en, "ES-D1 15-20 3 5")
    i = next(j for j, c in enumerate(en) if c.isdigit())
    mutated = en[:i] + str((int(en[i]) + 1) % 10) + en[i + 1 :]
    (r,) = run([e], [stmt(1, mutated)])
    assert r.status not in MATCHED


@given(st.permutations(range(4)))
def test_PBT_MATCH_04_determinism_across_guide_load_order(perm: list[int]) -> None:
    """PBT-MATCH-04. Validates: Requirements 6.9, 7.4 (NFR-009)."""
    ents = [entry(f"E-{i}", f"Statement number {w} about water.", f"ES-{i}") for i, w in enumerate(["one", "two", "three", "four"])]
    stmts = [stmt(i, f"Statement number {w} about water.") for i, w in enumerate(["one", "two", "three", "four"])]
    a = run(ents, stmts)
    b = run([ents[i] for i in perm], stmts)
    assert [(r.status, r.es_text) for r in a] == [(r.status, r.es_text) for r in b]


@given(base, st.lists(st.sampled_from(["and", "also", "again", "carefully"]), min_size=1, max_size=3))
@settings(max_examples=200)
def test_PBT_MATCH_05_no_substring_acceptance(en: str, extra: list[str]) -> None:
    """PBT-MATCH-05. entryEN + extra words is never matched. Validates: Requirement 6.4."""
    e = entry("U-1", en, "ES-U")
    (r,) = run([e], [stmt(1, en.rstrip(".") + " " + " ".join(extra) + ".")])
    assert r.status not in MATCHED and r.es_text is None


# --------------------------------------------------------------------------- corpus-dependent (skips honestly)
def _verified() -> list[dict]:
    p = GUIDE / "entries.json"
    if not p.exists():
        return []
    return [e for e in json.loads(p.read_text(encoding="utf-8"))["entries"] if e["verification"]["status"] == "VERIFIED"]


@pytest.mark.skipif(not _verified(), reason="no VERIFIED guide entries exist (human verification pending)")
def test_corpus_exact_roundtrip_for_verified_entries() -> None:
    ents = _verified()
    for e in ents[:50]:
        (r,) = run(ents, [stmt(1, e["en"].lstrip("- "))])
        assert r.status in MATCHED + ("UNMATCHED_AMBIGUOUS",)
        if r.status in MATCHED:
            assert r.es_text == e["es"]

