"""UT-NORM-01/02 and PBT-NORM-01/02/03 (task 0.5). Requirements: 6.5, 6.9 (SAFE-006, SAFE-007)."""

from __future__ import annotations

import unicodedata

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from ev_pipeline.match.normalize import digits, es_neg_count, key, neg_count

NEG_WORDS = ["not", "no", "never", "none", "nor", "without", "unless", "cannot", "don't", "isn't"]
INTERESTING = "\u201c\u201d\u2018\u2019\u2013\u2014\u2011\u2212\u00a0\u2009\u200b\u200c\u200d\ufeff\u00ae\u2122\u00a9()[],.;:'\"-"
text = st.text(alphabet=st.one_of(st.characters(blacklist_categories=("Cs",)), st.sampled_from(INTERESTING)), max_size=60)
sentence = st.lists(st.sampled_from(NEG_WORDS + ["Do", "give", "water", "15-20", "minutes", "if", "swallowed", "2.5", "oz."]),
                    min_size=1, max_size=14).map(" ".join)


def test_UT_NORM_01_quotes_dashes_and_trailing_period() -> None:
    assert key("\u201cDo not  induce vomiting.\u201d") == '"do not induce vomiting."'
    assert key("Do not  induce vomiting.") == "do not induce vomiting"
    assert key("Rinse for 15\u201320 minutes.") == "rinse for 15-20 minutes"
    assert key("  If   swallowed :  call ( now ) .") == "if swallowed: call (now)"


def test_UT_NORM_02_registered_mark_and_zero_width_removed() -> None:
    assert key("Warrior\u00ae II\u200b") == "warrior ii"


def test_key_does_not_expand_contractions_or_drop_words() -> None:
    assert key("Don't drink") == "don't drink"
    assert key("do not drink") != key("don't drink")


def test_key_only_drops_one_trailing_period() -> None:
    assert key("etc..") == "etc.."


@pytest.mark.negation
def test_negation_counts_by_token() -> None:
    assert neg_count("Do NOT give anything. Never! Without water, unless told. Don't.") == {
        "not": 1, "never": 1, "without": 1, "unless": 1, "n't": 1,
    }
    assert neg_count("a nothing known") == {}  # whole words only


@pytest.mark.negation
def test_es_negation_markers_are_whole_words() -> None:
    assert es_neg_count("No le administre nada. Sin agua.") >= 3  # ev-allow-spanish: negation-check input, not displayed
    assert es_neg_count("nombre") == 0  # ev-allow-spanish: whole-word check input


@given(text)
@settings(max_examples=500)
def test_PBT_NORM_01_idempotent(s: str) -> None:
    """PBT-NORM-01 / N1. Validates: Requirements 6.9, 7.4."""
    assert key(key(s)) == key(s)


@given(text)
@settings(max_examples=500)
def test_PBT_NORM_02_digits_preserved(s: str) -> None:
    """PBT-NORM-02 / N2. Validates: Requirement 6.5 (SAFE-007)."""
    assert digits(key(s)) == digits(unicodedata.normalize("NFKC", s))


@pytest.mark.negation
@given(sentence)
@settings(max_examples=500)
def test_PBT_NORM_03_negation_preserved_for_sentences(s: str) -> None:
    """PBT-NORM-03 / N3 on sentence-shaped input. Validates: Requirement 6.5 (SAFE-006)."""
    assert neg_count(key(s)) == neg_count(unicodedata.normalize("NFKC", s).casefold())


@pytest.mark.negation
@given(text)
@settings(max_examples=500)
def test_PBT_NORM_03_negation_preserved_for_arbitrary_text(s: str) -> None:
    """PBT-NORM-03 / N3 on arbitrary unicode, comparing against the raw casefolded NFKC text (no removals applied)."""
    assert neg_count(key(s)) == neg_count(unicodedata.normalize("NFKC", s).casefold())


@given(st.text(alphabet=st.characters(whitelist_categories=("Ll", "Lu", "Nd")), min_size=1, max_size=20))
def test_N4_alphanumeric_input_gives_nonempty_key(s: str) -> None:
    assert key(s) != ""
