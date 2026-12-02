"""Negation safety against the REAL guide corpus (task 0.8, PBT-MATCH-02 on real data). Requirements: 6.5 (SAFE-006).

Entries are treated as VERIFIED **in memory only** so the matcher logic can be exercised. No file is changed, no Spanish is
typed or generated, and the real verification status on disk is untouched. This tests the matcher, not the guide's correctness.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path

import pytest

from ev_pipeline.match.engine import MATCHED, Stmt, match_all
from ev_pipeline.match.index import build_index, guide_key
from ev_pipeline.match.normalize import neg_count
from ev_pipeline.segment.statements import split_sentences

GUIDE = Path(__file__).resolve().parents[2] / "data" / "guide" / "STGPL-2e-2024-12"
RAW = json.loads((GUIDE / "entries.json").read_text(encoding="utf-8"))["entries"]


def verified_in_memory() -> list[dict]:
    out = []
    for e in RAW:
        if e["pairing"] == "POSITIONAL_OK" and e["en"] and e["es"] and not e["isTemplate"]:
            c = copy.deepcopy(e)
            c["verification"] = {"status": "VERIFIED", "verifiedBy": "TEST-IN-MEMORY", "verifiedAt": "1970-01-01"}
            out.append(c)
    return out


ENTRIES = verified_in_memory()
IDX = build_index(ENTRIES, sentence_split=split_sentences)


def run(text: str, route: str | None = None, section: str = "FIRST_AID"):
    s = Stmt("s1", 1, (0, 0, 1, 1), section, 1, 1, "STATEMENT", text, route)
    return match_all([s], IDX, "L", "sha", "c", split_sentences)[0]


def single_sentence_entries() -> list[dict]:
    return [e for e in ENTRIES if len(split_sentences(e["en"].lstrip("- "))) == 1 and len(e["en"].split()) >= 4]


def test_corpus_is_large_enough_to_be_meaningful() -> None:
    assert len(ENTRIES) >= 150 and len(single_sentence_entries()) >= 100


@pytest.mark.negation
def test_every_exact_guide_sentence_matches_itself_and_returns_its_own_spanish() -> None:
    """Sanity: the matcher is not trivially rejecting everything."""
    ok = 0
    for e in single_sentence_entries():
        r = run(e["en"].lstrip("- "))
        if r.status in MATCHED:
            assert r.es_text == e["es"], e["entryId"]
            ok += 1
        else:
            assert r.status in ("UNMATCHED_AMBIGUOUS", "UNMATCHED_GUARD_FAILED"), (e["entryId"], r.status)
    assert ok >= 0.7 * len(single_sentence_entries())


@pytest.mark.negation
def test_inserting_a_negation_into_any_guide_sentence_never_matches() -> None:
    bad = []
    for e in single_sentence_entries():
        t = e["en"].lstrip("- ")
        mutated = re.sub(r"^(\W*)(\w)", lambda m: m.group(1) + "Do not " + m.group(2).lower(), t, count=1)
        if neg_count(mutated) == neg_count(t):
            continue
        r = run(mutated)
        if r.status in MATCHED:
            bad.append((e["entryId"], mutated))
    assert not bad, bad[:5]


@pytest.mark.negation
def test_removing_a_negation_from_any_guide_sentence_never_matches() -> None:
    checked = 0
    leaked = []
    for e in single_sentence_entries():
        t = e["en"].lstrip("- ")
        mutated = re.sub(r"\b(do not|must not|never|not)\b ?", "", t, count=1, flags=re.I)
        if mutated == t or neg_count(mutated) == neg_count(t):
            continue
        checked += 1
        r = run(mutated)
        if r.status in MATCHED:
            leaked.append((e["entryId"], mutated))
    # The real corpus has 12 single-sentence entries where removing one negation word changes the negation count
    # (measured, not assumed). Multi-sentence entries are covered by the span tests in test_matcher.py. The floor guards
    # against the loop silently exercising nothing if the corpus or the regex changes.
    assert checked >= 10, f"only {checked} negation-bearing entries found"
    assert not leaked, leaked[:5]


@pytest.mark.negation
def test_replacing_a_negation_with_its_opposite_word_never_matches() -> None:
    leaked = []
    for e in single_sentence_entries():
        t = e["en"].lstrip("- ")
        if re.search(r"\bunless\b", t, re.I):
            mutated = re.sub(r"\bunless\b", "if", t, flags=re.I)
            if run(mutated).status in MATCHED:
                leaked.append((e["entryId"], mutated))
        if re.search(r"\bwithout\b", t, re.I):
            mutated = re.sub(r"\bwithout\b", "with", t, flags=re.I)
            if run(mutated).status in MATCHED:
                leaked.append((e["entryId"], mutated))
    assert not leaked, leaked[:5]


def test_changing_any_numeral_in_a_guide_sentence_never_matches() -> None:
    leaked, checked = [], 0
    for e in single_sentence_entries():
        t = e["en"].lstrip("- ")
        m = re.search(r"\d", t)
        if not m:
            continue
        checked += 1
        mutated = t[: m.start()] + str((int(t[m.start()]) + 1) % 10) + t[m.start() + 1 :]
        if run(mutated).status in MATCHED:
            leaked.append((e["entryId"], mutated))
    assert checked >= 5 and not leaked, leaked[:5]


def test_extra_words_after_a_guide_sentence_never_match_and_are_reported_partial_or_unmatched() -> None:
    leaked = []
    for e in single_sentence_entries()[:120]:
        r = run(e["en"].lstrip("- ").rstrip(".") + " and then do something else entirely.")
        if r.status in MATCHED:
            leaked.append(e["entryId"])
    assert not leaked, leaked[:5]


def test_ambiguous_keys_in_the_real_guide_are_never_matched() -> None:
    assert IDX.ambiguous_keys is not None
    for k in sorted(IDX.ambiguous_keys):
        r = run(k)
        assert r.status not in MATCHED and r.es_text is None, k


def test_route_conflict_on_real_route_prefixed_entries_is_rejected() -> None:
    swallowed = [e for e in ENTRIES if guide_key(e["en"]).startswith("if swallowed")]
    assert swallowed
    for e in swallowed[:5]:
        r = run(e["en"].lstrip("- "), route="EYES")
        assert r.status not in MATCHED, e["entryId"]


def test_determinism_across_guide_load_order_on_real_corpus() -> None:
    import random

    ents = list(ENTRIES)
    random.Random(7).shuffle(ents)
    idx2 = build_index(ents, sentence_split=split_sentences)
    sample = single_sentence_entries()[:60]
    for e in sample:
        t = e["en"].lstrip("- ")
        s = Stmt("s1", 1, (0, 0, 1, 1), "FIRST_AID", 1, 1, "STATEMENT", t, None)
        a = match_all([s], IDX, "L", "sha", "c", split_sentences)[0]
        b = match_all([s], idx2, "L", "sha", "c", split_sentences)[0]
        assert (a.status, a.es_text, a.entry_refs) == (b.status, b.es_text, b.entry_refs)
