"""Number / unit / comparator preservation (SAFE-006; negative tests: changed quantity or unit).

Spanish strings here are short numeric-unit fragments used only as INPUTS to the checker; nothing is generated.
"""
# ruff: noqa: E501

from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ev_pipeline.match.quantities import compare, parse_number, quantities, same_quantities


def kinds(en: str, es: str) -> list[str]:
    return [d.kind for d in compare(en, es)]


# ------------------------------------------------------------------ English extraction
def test_single_quantity_with_unit() -> None:
    (q,) = quantities("Do not enter for 12 hours after application.", "en")
    assert (q.low, q.high, q.unit, q.comparator) == ("12", None, "hour", None)


@pytest.mark.parametrize("text", ["12-24 hours", "12 to 24 hours", "12\u201324 hours"])
def test_ranges_are_one_quantity_with_low_and_high(text: str) -> None:
    (q,) = quantities(text, "en")
    assert (q.low, q.high, q.unit) == ("12", "24", "hour")


@pytest.mark.parametrize("text", ["at least 50 ppm", "\u2265 50 ppm", ">= 50 ppm", "minimum 50 ppm"])
def test_lower_bound_comparators_normalize_to_gte(text: str) -> None:
    (q,) = quantities(text, "en")
    assert (q.comparator, q.low, q.unit) == (">=", "50", "ppm")


@pytest.mark.parametrize("text", ["no more than 5 gal", "at most 5 gallons", "\u2264 5 gal", "up to 5 gal"])
def test_upper_bound_comparators_normalize_to_lte(text: str) -> None:
    (q,) = quantities(text, "en")
    assert (q.comparator, q.low, q.unit) == ("<=", "5", "gallon")


def test_decimal_and_fraction_are_the_same_exact_value() -> None:
    assert quantities("0.5 oz", "en")[0].low == quantities("1/2 oz", "en")[0].low == "1/2"


def test_thousands_separator_in_english() -> None:
    assert quantities("1,000 ppm", "en")[0].low == "1000"


def test_percent_and_degrees() -> None:
    assert quantities("25% solution", "en")[0].unit == "percent"
    assert quantities("below 40\u00b0F", "en")[0].unit == "degree_f"


def test_unknown_following_word_is_not_a_unit() -> None:
    assert quantities("2 gloves", "en")[0].unit == ""


# ------------------------------------------------------------------ number parsing
@pytest.mark.parametrize(("tok", "lang", "want"), [
    ("1,000", "en", "1000"), ("1.5", "en", "3/2"), ("1,5", "en", "?"), ("0.50", "en", "1/2"),
    ("1,5", "es", "3/2"), ("1.5", "es", "3/2"), ("1.000", "es", "?"), ("1,000", "es", "?"),
    ("1.000,5", "es", "2001/2"), ("12", "es", "12"), ("3/4", "en", "3/4"), ("1/0", "en", "?"),
])
def test_parse_number(tok: str, lang: str, want: str) -> None:
    assert parse_number(tok, lang) == want  # type: ignore[arg-type]


# ------------------------------------------------------------------ preservation (positive)
@pytest.mark.parametrize(("en", "es"), [
    ("12 hours", "12 horas"),
    ("12-24 hours", "de 12 a 24 horas"),
    ("0.5 oz", "0,5 onzas"),
    ("0.5 oz", "0.5 onzas"),
    ("1,000 ppm", "1.000,0 ppm"),
    ("at least 50 ppm", "al menos 50 ppm"),
    ("no more than 5 gallons", "no mas de 5 galones"),
    ("25%", "25 %"),
    ("48 inches", "48 pulgadas"),
    ("in a 24-hour period", "en un periodo de 24 horas"),
    ("100g for adults", "100 g para adultos"),
    ("\u2265 14 mils", "\u2265 14 mil\u00e9simas de pulgada"),
    ("80 acres or less", "80 acres o menos"),
])
def test_equivalent_quantities_agree(en: str, es: str) -> None:  # ev-allow-spanish: numeric-unit fragments, checker input only
    assert compare(en, es) == [], compare(en, es)


def test_text_without_numbers_has_nothing_to_compare() -> None:
    assert same_quantities("Wear gloves.", "Use guantes.")  # ev-allow-spanish: checker input


# ------------------------------------------------------------------ negative: changed quantity, unit, comparator
@pytest.mark.parametrize(("en", "es", "want"), [
    ("12 hours", "24 horas", "VALUE"),
    ("12 hours", "12 minutos", "UNIT"),
    ("12-24 hours", "12 a 48 horas", "VALUE"),
    ("12-24 hours", "24 horas", "VALUE"),  # a range collapsed to its upper bound
    ("at least 50 ppm", "50 ppm", "COMPARATOR"),
    ("at least 50 ppm", "no mas de 50 ppm", "COMPARATOR"),
    ("0.5 oz", "5 onzas", "VALUE"),
    ("0.5 oz", "0,5 libras", "UNIT"),
    ("1 gallon", "1 galones x 2", "COUNT"),
    ("25%", "25 ppm", "UNIT"),
    ("5 feet", "5 pulgadas", "UNIT"),
    ("1,000 ppm", "1.000 ppm", "AMBIGUOUS"),
    ("1 oz", "1.000 onzas", "AMBIGUOUS"),
    ("12 hours", "dos horas", "COUNT"),
])
def test_any_change_to_value_unit_or_comparator_is_detected(en: str, es: str, want: str) -> None:  # ev-allow-spanish: checker input
    assert want in kinds(en, es), (en, es, compare(en, es))
    assert not same_quantities(en, es)


def test_a_quantity_that_vanished_in_translation_is_detected() -> None:
    assert kinds("Wait 12 hours and 4 days.", "Esperar 12 horas.") == ["COUNT"]  # ev-allow-spanish: checker input


def test_a_quantity_that_appeared_in_translation_is_detected() -> None:
    assert kinds("Wait.", "Esperar 12 horas.") == ["COUNT"]  # ev-allow-spanish: checker input


def test_chemical_names_copied_verbatim_are_not_false_alarms() -> None:
    assert compare("Contains 2,4-D.", "Contiene 2,4-D.") == []  # ev-allow-spanish: checker input


def test_changed_chemical_number_is_still_caught() -> None:
    assert compare("Contains 2,4-D.", "Contiene 2,5-D.") != []  # ev-allow-spanish: checker input


# ------------------------------------------------------------------ properties
@given(st.integers(0, 10**6), st.sampled_from([("hours", "horas"), ("ppm", "ppm"), ("oz", "onzas"), ("gallons", "galones"), ("feet", "pies")]))
def test_same_integer_and_matching_unit_always_agree(n: int, units: tuple[str, str]) -> None:  # ev-allow-spanish: checker input
    assert compare(f"{n} {units[0]}", f"{n} {units[1]}") == []


@given(st.integers(1, 999), st.integers(1, 999))
def test_different_integers_never_agree(a: int, b: int) -> None:
    if a != b:
        assert compare(f"{a} hours", f"{b} horas") != []  # ev-allow-spanish: checker input


@given(st.text(max_size=60))
def test_quantities_never_raises(text: str) -> None:
    quantities(text, "en")
    quantities(text, "es")
