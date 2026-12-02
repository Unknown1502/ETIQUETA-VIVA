"""Product identity resolution (SAFE-004, FR-004, docs/08 §3). Pure unit tests.

The recorded EPA response (fixtures/ppls_352-384.json) is real. Every other product below is SYNTHETIC test data, built by `prod()`.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

from ev_pipeline.ppls.identity import alias_map, normalize_regno, resolve
from ev_pipeline.ppls.schema import LabelFile, Product, validate_response

FIX = Path(__file__).parent / "fixtures"
REAL = validate_response("352-384", json.loads((FIX / "ppls_352-384.json").read_bytes()))


def prod(pid: str, name: str = "SYNTHETIC PRODUCT", status: str = "Active", transfers: list[str] | None = None,
         label_regnos: list[str] | None = None, registrant: str = "SYNTHETIC CO") -> Product:
    files = [
        LabelFile(f"{int(pid.split('-')[0]):06d}-{int(pid.split('-')[1]):05d}-2025010{i}", "x.pdf", rn, f"2025-01-0{i}")
        for i, rn in enumerate(label_regnos or [pid], start=1)
    ]
    return Product(pid, pid, name, status, "Danger", False, registrant, [], [], files,
                   transfers=[{"previous_eparegno": t, "previous_company": "OLD CO", "transferred_date": "January 1, 2020"}
                              for t in transfers or []])


# ------------------------------------------------------------------ normalization
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("352-384", "352-384"),
        (" 352 \u2013 384 ", "352-384"),  # en dash and spaces
        ("000352-00384", "352-384"),  # zero padding as printed in PPLS file names
        ("352\u2011384", "352-384"),  # non-breaking hyphen
        ("352.384", "352-384"),
        ("352 384", "352-384"),
        ("100-1295-AA", None),  # distributor part must be numeric
        ("432-1234-5678", "432-1234-5678"),  # 3-part distributor registration
    ],
)
def test_normalize_accepts_common_typed_forms(raw: str, expected: str | None) -> None:
    n = normalize_regno(raw)
    if expected is None:
        assert n.status == "INVALID" and n.value is None
    else:
        assert (n.status, n.value) == ("OK", expected)


@pytest.mark.parametrize("raw", ["352384", "", "   ", "abc", "352-", "-384", "352-384-1-2", "1234567-1", "1-123456", "352-38x"])
def test_normalize_never_guesses_a_missing_separator_or_garbage(raw: str) -> None:
    n = normalize_regno(raw)
    assert n.status == "INVALID" and n.value is None, raw


@pytest.mark.parametrize("raw", ["CA-190001", "ca 190001", "WA-170005"])
def test_state_special_local_need_numbers_are_reported_unsupported(raw: str) -> None:
    n = normalize_regno(raw)
    assert n.status == "SLN_UNSUPPORTED" and n.value is None


@given(st.integers(1, 999999), st.integers(1, 99999))
def test_normalize_is_idempotent_and_padding_invariant(company: int, product: int) -> None:
    canon = f"{company}-{product}"
    padded = f"{company:06d}-{product:05d}"
    assert normalize_regno(padded).value == canon
    assert normalize_regno(canon).value == canon
    again = normalize_regno(normalize_regno(padded).value or "")
    assert again.value == canon


# ------------------------------------------------------------------ resolution on the REAL recording
def test_old_registration_resolves_to_current_product_and_is_not_preselected() -> None:
    r = resolve("352-384", REAL)
    assert r.kind == "PREVIOUS_TRANSFER"
    assert [c.product_id for c in r.candidates] == ["61842-55"]
    assert r.candidates[0].transfer is not None
    assert r.candidates[0].transfer["previous_eparegno"] == "352-384"
    assert r.requires_confirmation is True
    assert r.preselected is None, "a transferred number must never be silently selected"
    assert "61842-55" in r.message


def test_current_registration_is_preselected_but_still_requires_confirmation() -> None:
    r = resolve("61842-55", REAL)
    assert r.kind == "CURRENT"
    assert r.preselected == "61842-55"
    assert r.requires_confirmation is True


def test_padded_current_registration_matches_the_same_product() -> None:
    assert resolve("061842-00055", REAL).candidates == resolve("61842-55", REAL).candidates


# ------------------------------------------------------------------ synthetic cases
def test_unknown_number_is_not_found_and_never_falls_back_to_a_near_match() -> None:
    r = resolve("61842-56", REAL)  # one digit off a real product
    assert r.kind == "NOT_FOUND" and r.candidates == [] and r.preselected is None


def test_invalid_input_returns_invalid_without_consulting_the_catalog() -> None:
    r = resolve("352384", REAL)
    assert r.kind == "INVALID" and r.candidates == [] and r.preselected is None


def test_sln_input_is_reported_not_resolved() -> None:
    assert resolve("CA-190001", [prod("100-1")]).kind == "SLN_UNSUPPORTED"


def test_same_number_on_two_products_is_ambiguous_and_lists_both() -> None:
    a = prod("100-1", "SYNTHETIC A", transfers=["55-5"])
    b = prod("200-2", "SYNTHETIC B", transfers=["55-5"])
    r = resolve("55-5", [a, b])
    assert r.kind == "AMBIGUOUS"
    assert [c.product_id for c in r.candidates] == ["100-1", "200-2"]
    assert r.preselected is None and r.requires_confirmation is True


def test_label_printed_registration_is_an_alias_of_its_product() -> None:
    p = prod("100-1", label_regnos=["100-1", "100-1-264"])
    r = resolve("100-1-264", [p])
    assert r.kind == "LABEL_REGNO" and r.candidates[0].product_id == "100-1"
    assert r.preselected is None, "only an exact CURRENT match may be preselected"


def test_inactive_product_is_never_preselected_and_says_so() -> None:
    p = prod("100-1", status="Canceled")
    r = resolve("100-1", [p])
    assert r.kind == "CURRENT" and r.preselected is None
    assert "Canceled" in r.message


def test_one_product_reached_by_several_aliases_keeps_the_most_specific_kind() -> None:
    p = prod("100-1", transfers=["100-1", "7-7"], label_regnos=["100-1", "7-7"])  # 7-7 is both a transfer and a label number
    assert [c.kind for c in resolve("100-1", [p]).candidates] == ["CURRENT"]
    r = resolve("7-7", [p])
    assert [c.kind for c in r.candidates] == ["PREVIOUS_TRANSFER"] and r.kind == "PREVIOUS_TRANSFER"


def test_number_that_is_current_for_one_and_previous_for_another_is_ambiguous() -> None:
    cur = prod("100-1")
    other = prod("200-2", transfers=["100-1"])
    r = resolve("100-1", [cur, other])
    assert r.kind == "AMBIGUOUS" and r.preselected is None
    assert {c.kind for c in r.candidates} == {"CURRENT", "PREVIOUS_TRANSFER"}


def test_alias_map_covers_current_previous_and_label_numbers() -> None:
    p = prod("100-1", transfers=["9-9"], label_regnos=["100-1", "100-1-5"])
    m = alias_map([p])
    assert {k: v[0][1] for k, v in m.items()} == {"100-1": "CURRENT", "9-9": "PREVIOUS_TRANSFER", "100-1-5": "LABEL_REGNO"}


@given(st.text(max_size=30))
def test_resolve_never_raises_and_never_preselects_on_non_exact_input(raw: str) -> None:
    r = resolve(raw, [prod("100-1"), prod("200-2", transfers=["300-3"])])
    assert r.kind in {"CURRENT", "PREVIOUS_TRANSFER", "LABEL_REGNO", "AMBIGUOUS", "NOT_FOUND", "INVALID", "SLN_UNSUPPORTED"}
    if r.preselected is not None:
        assert r.kind == "CURRENT" and len(r.candidates) == 1
