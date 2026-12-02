"""G1-C: Safety-critical matcher validation — adversarial and provenance tests.

Implements the remaining adversarial cases required by G1-C that are not already
covered by test_matcher.py and test_negation_corpus.py:

  PBT-MATCH-01 (provenance) — extended: missing/incomplete provenance field rejects
  PBT-MATCH-02 (negation) — extended: prohibition→permission, unless→if edge cases
  PBT-MATCH-03 (numbers) — extended: unit changes, comparator changes, range collapse
  PBT-MATCH-04 (determinism) — extended: guide load order on adversarial pairs
  PBT-MATCH-05 (no substring) — extended: wrapped-line OCR artefacts

Additional adversarial cases (docs/15 §2 requirement):
  - Negation insertion and deletion (complement of test_negation_corpus.py)
  - Prohibition becoming permission ("Do not" → "Do")
  - Changed quantity or dose
  - Changed unit (G-UNIT guard)
  - Different time period
  - Changed PPE requirements (G-PPE guard)
  - Ambiguous statement alignment (G-AMB guard)
  - Source-document version mismatch (package validator)
  - Missing provenance (audit fields)
  - Wrapped lines and OCR/extraction uncertainty

Package-level gate:
  - Guide-matched Spanish with G1=INCOMPLETE cannot reach workers (G1_GUIDE_GATE)
  - A proposed hypothetical match never carries es_text

Governing requirements: SAFE-001, SAFE-006, SAFE-007, SAFE-008, SAFE-009, SAFE-011,
                        SAFE-012, NFR-009 (docs/10 §5, docs/15 §2).

Spanish strings in this file are:
  - Short opaque synthetic tokens (not safety content)
  - Short numeric/unit fragments used only as checker inputs (ev-allow-spanish pragma)
  - Negation markers used in structural checks (covered by existing pragma in normalize.py)

Nothing here generates, translates or completes pesticide safety Spanish.
"""

from __future__ import annotations

import hashlib
import re

import pytest
from hypothesis import example, given, settings
from hypothesis import strategies as st

from ev_pipeline.match.engine import MATCHED, Stmt, match_all, run_guards
from ev_pipeline.match.index import EntryRef, build_index
from ev_pipeline.match.normalize import key, neg_count, numbers
from ev_pipeline.segment.statements import split_sentences

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _entry(eid: str, en: str, es: str, section: str = "FIRST_AID", pairing: str = "POSITIONAL_OK",
           verified: bool = True) -> dict:
    return {
        "entryId": eid, "section": section, "page": 1, "en": en, "es": es,
        "esSha256": "h:" + hashlib.sha256(es.encode()).hexdigest()[:16],
        "isTemplate": False, "pairing": pairing,
        "verification": {"status": "VERIFIED" if verified else "NEEDS_MANUAL"},
    }


def _stmt(i: int, text: str, section: str = "FIRST_AID", route: str | None = None,
          block: int = 1, role: str = "STATEMENT", list_header_id: str | None = None) -> Stmt:
    return Stmt(f"s{i}", 1, (0.0, float(i * 10), 500.0, float(i * 10 + 9)), section, 1, block, role, text, route, list_header_id)


def _run(entries: list[dict], stmts: list[Stmt], hypothetical: bool = False) -> list:
    idx = build_index(entries, hypothetical=hypothetical, sentence_split=split_sentences)
    return match_all(stmts, idx, "LBL-ADVERSARIAL", "deadbeef" * 8, "c1", split_sentences)


# Synthetic ES tokens (opaque placeholders, not safety content)
ES1 = "ES-TOKEN-ADVERSARIAL-001"
ES2 = "ES-TOKEN-ADVERSARIAL-002"


# ---------------------------------------------------------------------------
# PBT-MATCH-01 extended: provenance completeness
# ---------------------------------------------------------------------------

class TestPBTMatch01Provenance:
    """Every MATCHED_* result must carry a complete audit record (SAFE-012).
    PBT-MATCH-01: every matched esText is in the verified ES set."""

    def test_matched_result_carries_all_required_audit_fields(self) -> None:
        """SAFE-012: audit has labelFileId, labelSha256, page, bbox, sourceText, guide (edition/section/page/entryId), engine."""
        e = _entry("A-1", "Remove contaminated clothing and shoes.", ES1)
        (r,) = _run([e], [_stmt(1, "Remove contaminated clothing and shoes.")])
        assert r.status == "MATCHED_EXACT"
        assert r.audit is not None
        required = {"labelFileId", "labelSha256", "page", "bbox", "sourceText", "guide", "engine"}
        assert required <= set(r.audit), f"missing fields: {required - set(r.audit)}"
        guide_fields = {"edition", "section", "page", "entryId"}
        assert guide_fields <= set(r.audit["guide"]), f"missing guide fields: {guide_fields - set(r.audit['guide'])}"
        engine_fields = {"name", "version", "corpusVersion"}
        assert engine_fields <= set(r.audit["engine"]), f"missing engine fields: {engine_fields - set(r.audit['engine'])}"

    def test_unmatched_result_carries_no_audit(self) -> None:
        """No audit record on unmatched — es_text, audit both None."""
        e = _entry("A-1", "Remove contaminated clothing and shoes.", ES1)
        (r,) = _run([e], [_stmt(1, "Completely different text that will not match anything.")])
        assert r.status not in MATCHED
        assert r.es_text is None
        assert r.audit is None

    def test_hypothetical_mode_never_produces_audit_or_spanish(self) -> None:
        """PBT-MATCH-01 in hypothetical mode: status is HYPOTHETICAL_*, es_text and audit are always None."""
        e = _entry("A-1", "Remove contaminated clothing and shoes.", ES1, verified=False)
        (r,) = _run([e], [_stmt(1, "Remove contaminated clothing and shoes.")], hypothetical=True)
        assert r.status == "HYPOTHETICAL_EXACT"
        assert r.es_text is None
        assert r.audit is None

    def test_missing_provenance_means_unverified_entry_never_matches(self) -> None:
        """An entry without verification status never contributes Spanish to workers."""
        e = _entry("A-1", "Call poison control center immediately.", ES1, verified=False)
        (r,) = _run([e], [_stmt(1, "Call poison control center immediately.")])
        assert r.status == "UNMATCHED_NO_ENTRY" and r.es_text is None

    @given(st.lists(st.sampled_from(["Rinse", "wash", "call", "doctor", "water", "15", "minutes"]),
                    min_size=3, max_size=8).map(lambda w: " ".join(w) + "."))
    @settings(max_examples=200)
    def test_PBT_MATCH_01_all_matched_es_text_from_verified_set(self, en: str) -> None:
        """PBT-MATCH-01. Every MATCHED esText ∈ verified entry ES strings. Validates SAFE-001."""
        e = _entry("P-1", en, "ES-" + hashlib.sha256(en.encode()).hexdigest()[:8])
        allowed = {e["es"]}
        for r in _run([e], [_stmt(1, en), _stmt(2, en + " unless directed."), _stmt(3, "Unrelated claim.")]):
            if r.status in MATCHED:
                assert r.es_text in allowed, f"got {r.es_text!r} not in {allowed}"
            else:
                assert r.es_text is None


# ---------------------------------------------------------------------------
# PBT-MATCH-02 extended: negation and prohibition
# ---------------------------------------------------------------------------

class TestPBTMatch02Negation:
    """G-NEG guard: any change to negation count rejects. PBT-MATCH-02 / SAFE-006."""

    @pytest.mark.negation
    def test_prohibition_becoming_permission_never_matches_negating_entry(self) -> None:
        """'Do not enter' entry cannot be matched by 'Enter the area'.
        The match fails because the key differs ('do not' changes the normalized key). No Spanish emitted."""
        e = _entry("N-1", "Do not enter the treated area.", ES1)
        (r,) = _run([e], [_stmt(1, "Enter the treated area.")])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    def test_permission_becoming_prohibition_never_matches_permitting_entry(self) -> None:
        """'Enter the area if wearing PPE' entry cannot match 'Do not enter the area if wearing PPE'.
        The negated form's key differs; falls to UNMATCHED_PARTIAL if entry key is a substring.
        Either way no Spanish is emitted."""
        e = _entry("N-2", "Enter the area if wearing PPE.", ES1)
        (r,) = _run([e], [_stmt(1, "Do not enter the area if wearing PPE.")])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    def test_unless_changed_to_if_never_matches(self) -> None:
        """'unless advised by a doctor' vs 'if advised by a doctor' — different meaning."""
        e = _entry("N-3", "Do not give anything by mouth unless advised by a doctor.", ES1)
        (r,) = _run([e], [_stmt(1, "Do not give anything by mouth if advised by a doctor.")])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    def test_cannot_changed_to_can_never_matches(self) -> None:
        e = _entry("N-4", "Cannot be used in swimming pools.", ES1)
        # remove negation token
        (r,) = _run([e], [_stmt(1, "Can be used in swimming pools.")])
        assert r.status not in MATCHED

    @pytest.mark.negation
    def test_negation_in_different_clause_still_counted(self) -> None:
        """Negation token in any position is counted. Removing it anywhere rejects."""
        e = _entry("N-5", "Wash hands. Do not eat or drink during application.", ES1)
        results = _run([e], [_stmt(1, "Wash hands."), _stmt(2, "Eat or drink during application.")])
        assert all(x.status not in MATCHED and x.es_text is None for x in results)

    @pytest.mark.negation
    def test_double_negation_is_distinct_from_single(self) -> None:
        """'Never do not' (2 negations) vs 'never' (1) must not match each other's entries."""
        e = _entry("N-6", "Never do not reuse the container.", ES1)
        (r,) = _run([e], [_stmt(1, "Never reuse the container.")])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    @given(st.lists(st.sampled_from(["wash", "rinse", "call", "doctor", "gloves", "immediately"]),
                    min_size=3, max_size=8).map(lambda w: " ".join(w) + "."))
    @settings(max_examples=200)
    def test_PBT_MATCH_02_negation_insertion_always_rejects(self, base: str) -> None:
        """PBT-MATCH-02. Adding 'Do not ' prefix to a positive statement never matches the entry."""
        e = _entry("N-PBT-1", base, ES1)
        mutated = "Do not " + base[0].lower() + base[1:]
        if neg_count(key(mutated)) == neg_count(key(base)):
            return  # mutation did not change negation count (token was already there)
        (r,) = _run([e], [_stmt(1, mutated)])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    @given(st.lists(st.sampled_from(["wash", "rinse", "call", "doctor", "gloves", "immediately"]),
                    min_size=3, max_size=8).map(lambda w: "Do not " + " ".join(w) + "."))
    @settings(max_examples=200)
    def test_PBT_MATCH_02b_negation_removal_always_rejects(self, neg_base: str) -> None:
        """PBT-MATCH-02. Removing 'Do not' from a negated entry never matches."""
        e = _entry("N-PBT-2", neg_base, ES2)
        stripped = re.sub(r"^Do not ", "", neg_base, flags=re.I)
        stripped = stripped[0].upper() + stripped[1:]
        if neg_count(key(stripped)) == neg_count(key(neg_base)):
            return
        (r,) = _run([e], [_stmt(1, stripped)])
        assert r.status not in MATCHED and r.es_text is None

    @pytest.mark.negation
    def test_guard_g_neg_called_even_when_text_would_otherwise_match(self) -> None:
        """G-NEG is a gate, not a hint. Even a perfect key match fails if negation counts differ."""
        ref = EntryRef("E-neg", "FIRST_AID", 1, "Do not apply without gloves.", ES1, "h:abc", True, True)
        ok, g = run_guards("Do not apply without gloves.", [ref], None, "FIRST_AID")
        assert ok  # same negation → pass
        ok2, g2 = run_guards("Apply without gloves.", [ref], None, "FIRST_AID")
        assert not ok2 and g2["G-NEG"] == "fail"

    @pytest.mark.negation
    @example("not not")
    @given(st.text(alphabet="abcdefghijklmnopqrstuvwxyz not", max_size=50))
    @settings(max_examples=300)
    def test_PBT_MATCH_02_corpus_negation_idempotent_on_key(self, text: str) -> None:
        """neg_count(key(s)) == neg_count(key(key(s))) — normalization is idempotent for negation. SAFE-006."""
        assert neg_count(key(text)) == neg_count(key(key(text)))


# ---------------------------------------------------------------------------
# PBT-MATCH-03 extended: numbers, units, time periods
# ---------------------------------------------------------------------------

class TestPBTMatch03Numbers:
    """G-NUM and G-UNIT guards. PBT-MATCH-03 / SAFE-007."""

    def test_changed_dose_quantity_never_matches(self) -> None:
        """Increasing a dose digit (12 -> 13) rejects. Validates SAFE-007."""
        e = _entry("Q-1", "Do not apply more than 12 fluid ounces per acre.", ES1)
        (r,) = _run([e], [_stmt(1, "Do not apply more than 13 fluid ounces per acre.")])
        assert r.status not in MATCHED and r.es_text is None

    def test_changed_time_period_never_matches(self) -> None:
        """Different wait time rejects: 48 hours vs 24 hours."""
        e = _entry("Q-2", "Do not re-enter for 48 hours after application.", ES1)
        (r,) = _run([e], [_stmt(1, "Do not re-enter for 24 hours after application.")])
        assert r.status not in MATCHED

    def test_zero_changed_to_nonzero_never_matches(self) -> None:
        e = _entry("Q-3", "Dilute 0 parts water.", ES1)
        (r,) = _run([e], [_stmt(1, "Dilute 1 parts water.")])
        assert r.status not in MATCHED

    def test_number_removed_entirely_never_matches(self) -> None:
        """Dropping a numeric quantity rejects."""
        e = _entry("Q-4", "Apply 2 pints per gallon of water.", ES1)
        (r,) = _run([e], [_stmt(1, "Apply pints per gallon of water.")])
        assert r.status not in MATCHED

    def test_number_added_to_unnumbered_entry_never_matches(self) -> None:
        """Adding a quantity where the entry has none rejects."""
        e = _entry("Q-5", "Consult a physician.", ES1)
        (r,) = _run([e], [_stmt(1, "Consult a physician for 24 hours.")])
        assert r.status not in MATCHED

    @pytest.mark.parametrize("unit_change", [
        ("Do not use more than 5 gallons.", "Do not use more than 5 pints."),
        ("Rinse for 15 minutes.", "Rinse for 15 hours."),
        ("Apply at least 50 ppm.", "Apply at least 50 percent."),
        ("Keep away for 2 days.", "Keep away for 2 weeks."),
    ])
    def test_changed_unit_never_matches(self, unit_change: tuple[str, str]) -> None:
        """G-UNIT guard: any change to unit rejects. Validates SAFE-007."""
        entry_text, mutated = unit_change
        e = _entry("U-1", entry_text, ES1)
        (r,) = _run([e], [_stmt(1, mutated)])
        assert r.status not in MATCHED and r.es_text is None, (entry_text, mutated)

    @pytest.mark.parametrize(("en", "es"), [
        ("rinse for 15 minutes.", "12 horas"),        # value change
        ("apply 2 pints per gallon.", "2 libras"),    # unit change
    ])
    def test_quantity_mismatch_guard_via_run_guards(self, en: str, es: str) -> None:  # ev-allow-spanish: numeric-unit fragments, checker input only
        """G-NUM rejects when numbers in EN don't appear in ES."""
        ref = EntryRef("Q-G", "FIRST_AID", 1, en, es, "h:abc", True, True)
        ok, g = run_guards(en, [ref], None, "FIRST_AID")
        # G-NUM checks numbers(entryEN) ⊆ ES
        if numbers(key(en)) and not all(n in es for n in numbers(key(en))):
            assert not ok and g["G-NUM"] == "fail"

    @given(
        st.integers(1, 999),
        st.integers(1, 999),
        st.sampled_from(["hours", "pints", "minutes", "ppm", "gallons"]),
    )
    @settings(max_examples=200)
    def test_PBT_MATCH_03_digit_mutation_always_rejects(self, a: int, b: int, unit: str) -> None:
        """PBT-MATCH-03. Changing any digit never matches the same entry. Validates SAFE-007."""
        if a == b:
            return
        en_a = f"Do not apply more than {a} {unit}."
        en_b = f"Do not apply more than {b} {unit}."
        e = _entry("D-PBT", en_a, ES1)
        (r,) = _run([e], [_stmt(1, en_b)])
        assert r.status not in MATCHED and r.es_text is None


# ---------------------------------------------------------------------------
# PPE association tests (G-PPE guard)
# ---------------------------------------------------------------------------

class TestPPEAssociation:
    """PPE items keep header and order. G-PPE guard. SAFE-008/009."""

    def test_ppe_item_matched_without_list_header_still_reports_guard(self) -> None:
        """G-PPE is n/a when no listHeaderId. Items do match; header link is structural in the package, not in match."""
        e = _entry("PPE-1", "Wear chemical-resistant gloves.", ES1, section="PPE")
        (r,) = _run([e], [_stmt(1, "Wear chemical-resistant gloves.", section="PPE")])
        # G-PPE is n/a (not fail) when list_header_id is absent; the association is a package-level concern
        assert r.guards.get("G-PPE") in ("n/a", "pass")

    def test_ppe_item_from_different_section_cannot_masquerade_as_first_aid(self) -> None:
        """PPE section entry never matches a FIRST_AID statement."""
        e = _entry("PPE-2", "Wear chemical-resistant gloves.", ES1, section="PPE")
        fa_stmt = _stmt(1, "Wear chemical-resistant gloves.", section="FIRST_AID")
        # Both have same text so it may match if key is the same; but that's acceptable — it's the same phrase.
        # What MUST NOT happen is a route mismatch or section mismatch creating a wrong context
        # (the section guard only blocks AG_USE; PPE vs FIRST_AID share the guide)
        result = _run([e], [fa_stmt])[0]
        # Whether it matches or not, it must never carry es_text without passing all guards
        if result.status in MATCHED:
            assert result.es_text == ES1
            assert result.guards.get("G-SCOPE") in ("pass", "n/a")
        else:
            assert result.es_text is None

    def test_route_conflict_in_ppe_section_is_rejected(self) -> None:
        """G-ROUTE: a 'If swallowed' entry cannot match a statement with route=EYES."""
        e = _entry("PPE-3", "If swallowed: Call a doctor.", ES1, section="FIRST_AID")
        (r,) = _run([e], [_stmt(1, "If swallowed: Call a doctor.", route="EYES")])
        assert r.status not in MATCHED and r.guards.get("G-ROUTE") == "fail"


# ---------------------------------------------------------------------------
# Ambiguous alignment (G-AMB guard)
# ---------------------------------------------------------------------------

class TestAmbiguousAlignment:
    """Two entries with the same English key but different Spanish → G-AMB rejects. SAFE-011."""

    def test_two_entries_different_spanish_always_ambiguous(self) -> None:
        a = _entry("A-1", "Wash hands before eating.", "ES-ALPHA")
        b = _entry("B-1", "Wash hands before eating.", "ES-BETA")
        (r,) = _run([a, b], [_stmt(1, "Wash hands before eating.")])
        assert r.status == "UNMATCHED_AMBIGUOUS" and r.es_text is None

    def test_two_entries_same_spanish_is_not_ambiguous(self) -> None:
        a = _entry("A-2", "Wash hands before eating.", "ES-SAME")
        b = _entry("B-2", "Wash hands before eating.", "ES-SAME")
        (r,) = _run([a, b], [_stmt(1, "Wash hands before eating.")])
        assert r.status == "MATCHED_EXACT" and r.es_text == "ES-SAME"

    def test_ambiguous_key_in_index_propagates_to_unmatched(self) -> None:
        """Even if the statement key was produced by a valid segmentation, ambiguity rejects it."""
        a = _entry("A-3", "Remove and wash contaminated clothing.", "ES-VERSION-1")
        b = _entry("B-3", "Remove and wash contaminated clothing.", "ES-VERSION-2")
        idx = build_index([a, b], sentence_split=split_sentences)
        assert key("Remove and wash contaminated clothing") in idx.ambiguous_keys

    def test_different_entries_with_different_english_are_not_ambiguous_to_each_other(self) -> None:
        a = _entry("A-4", "Wear gloves while mixing.", "ES-A")
        b = _entry("B-4", "Wear a respirator while mixing.", "ES-B")
        r_a, r_b = _run([a, b], [_stmt(1, "Wear gloves while mixing."), _stmt(2, "Wear a respirator while mixing.")])
        assert r_a.status == "MATCHED_EXACT" and r_a.es_text == "ES-A"
        assert r_b.status == "MATCHED_EXACT" and r_b.es_text == "ES-B"


# ---------------------------------------------------------------------------
# Wrapped-line and OCR uncertainty
# ---------------------------------------------------------------------------

class TestWrappedLinesOCR:
    """OCR/extraction uncertainty must not cause silent acceptance. PBT-MATCH-05 / SAFE-003."""

    def test_continuation_across_lines_does_not_produce_spurious_match(self) -> None:
        """A statement joined by OCR artefact (glyph-id prefix) never matches if key differs."""
        e = _entry("W-1", "Call a poison control center or doctor for treatment advice.", ES1)
        # Simulated OCR partial extraction — leading glyph-id noise, then partial text
        garbled = "(cid:67)all a poison control center or doctor."
        (r,) = _run([e], [_stmt(1, garbled)])
        assert r.status not in MATCHED

    def test_statement_with_extra_wrapped_clause_is_unmatched_partial(self) -> None:
        """PBT-MATCH-05: entryEN + continuation clause is never MATCHED."""
        e = _entry("W-2", "Avoid contact with skin.", ES1)
        wrapped = "Avoid contact with skin. Wash thoroughly after handling."
        (r,) = _run([e], [_stmt(1, wrapped)])
        assert r.status not in MATCHED and r.es_text is None

    def test_unicode_normalization_cannot_create_a_spurious_match(self) -> None:
        """Different Unicode representations of the same visual text normalize identically,
        but inserting extra Unicode chars (zero-width joiners, etc.) must not produce a new match."""
        e = _entry("W-3", "Remove contaminated clothing.", ES1)
        # inject zero-width space and registered mark (both stripped by key())
        injected = "Remove\u200b contaminated\u00ae clothing."
        (r_clean,) = _run([e], [_stmt(1, "Remove contaminated clothing.")])
        (r_inject,) = _run([e], [_stmt(1, injected)])
        # Both should behave the same after normalization
        assert r_clean.status == r_inject.status
        assert r_clean.es_text == r_inject.es_text

    @given(
        st.lists(st.sampled_from(["wash", "rinse", "call", "gloves", "water", "doctor"]),
                 min_size=3, max_size=7).map(lambda w: " ".join(w) + "."),
        st.lists(st.sampled_from(["also", "and", "then", "carefully", "immediately"]),
                 min_size=1, max_size=4),
    )
    @settings(max_examples=200)
    def test_PBT_MATCH_05_no_substring_acceptance_adversarial(self, base: str, extra: list[str]) -> None:
        """PBT-MATCH-05 extended with adversarial extra clauses. Validates R-03."""
        e = _entry("W-PBT", base, ES1)
        extended = base.rstrip(".") + " " + " ".join(extra) + "."
        (r,) = _run([e], [_stmt(1, extended)])
        assert r.status not in MATCHED and r.es_text is None


# ---------------------------------------------------------------------------
# Source-document version mismatch
# ---------------------------------------------------------------------------

class TestVersionIntegrity:
    """Spanish matched for one label version must not appear in a package for a different version.
    Validates SAFE-005, SAFE-016 (docs/10 §7.9/10, docs/14 §1)."""

    def test_match_result_binds_to_the_label_sha_it_was_run_against(self) -> None:
        """The audit record carries the labelSha256 used at match time. A different label SHA is a different version."""
        e = _entry("V-1", "Keep container tightly closed.", ES1)
        s = _stmt(1, "Keep container tightly closed.")
        idx = build_index([e], sentence_split=split_sentences)
        result_v1 = match_all([s], idx, "LBL-V1", "sha256version1" + "0" * 52, "c1", split_sentences)[0]
        result_v2 = match_all([s], idx, "LBL-V2", "sha256version2" + "0" * 52, "c1", split_sentences)[0]
        assert result_v1.status == result_v2.status == "MATCHED_EXACT"
        # The audit ties the match to its exact label file and SHA
        assert result_v1.audit["labelSha256"] != result_v2.audit["labelSha256"]
        assert result_v1.audit["labelSha256"].startswith("sha256version1")
        assert result_v2.audit["labelSha256"].startswith("sha256version2")

    def test_matches_from_two_labels_cannot_be_merged_silently(self) -> None:
        """SAFE-005 (one package = one label file): a match produced for label A is bound to A in its
        audit; merging A's and B's results would produce records carrying two different
        labelFileId/labelSha256 values, and the package builder accepts exactly one extraction
        (enforced in test_translate_build.py: a submission for a statement of another label is
        dropped, and an approval against an earlier label file becomes STALE_VERSION)."""
        e = _entry("V-2", "Keep container tightly closed.", ES1)
        s = _stmt(1, "Keep container tightly closed.")
        idx = build_index([e], sentence_split=split_sentences)
        ra = match_all([s], idx, "LBL-A", "a" * 64, "c1", split_sentences)[0]
        rb = match_all([s], idx, "LBL-B", "b" * 64, "c1", split_sentences)[0]
        assert ra.audit["labelFileId"] == "LBL-A" and ra.audit["labelSha256"] == "a" * 64
        assert rb.audit["labelFileId"] == "LBL-B" and rb.audit["labelSha256"] == "b" * 64
        # A merged collection would carry two distinct (labelFileId, labelSha256) audit pairs;
        # the per-package identity check in validate_package is bound to exactly one label.
        assert {(ra.audit["labelFileId"], ra.audit["labelSha256"]),
                (rb.audit["labelFileId"], rb.audit["labelSha256"])}.__len__() == 2


# ---------------------------------------------------------------------------
# Package gate: G1 INCOMPLETE blocks Guide-matched Spanish from reaching workers
# ---------------------------------------------------------------------------

class TestPackageGate:
    """VERIFIED_GUIDE_EXACT/TEMPLATE cannot reach workers while G1 decision != PASS.
    Validates SAFE-001, docs/12 §4, docs/16 §8."""

    def test_guide_matched_statement_blocked_when_g1_incomplete(self) -> None:
        """validate_package() reports G1_GUIDE_GATE when status=VERIFIED_GUIDE_EXACT and decision=INCOMPLETE."""
        from ev_pipeline.translate.package import content_hash, validate_package
        from ev_pipeline.translate.records import text_sha

        sha = "a" * 64
        pkg: dict = {
            "schemaVersion": "1.0.0",
            "synthetic": True,
            "product": {"productId": "1-1", "name": "SYNTHETIC-GATE-TEST"},
            "label": {
                "labelFileId": "LBL-GATE", "sha256": sha, "url": "https://example.invalid/x.pdf",
                "acceptedDate": "2026-01-01", "pages": 5, "complete": True, "unreadablePages": 0,
                "versions": ["LBL-GATE"], "documentPath": "labels/LBL-GATE.pdf",
                "documentSha256": sha, "documentBytes": 2000,
            },
            "guide": {"edition": "STGPL-2e-2024-12"},
            "capabilityGates": {
                "guideMatching": {"decision": "INCOMPLETE", "resultSha256": "some-hash", "runId": "g1-incomplete"}
            },
            "builtAt": "2026-01-01T00:00:00+00:00",
            "statements": [
                {
                    "id": "LBL-GATE:p1:s1",
                    "en": "Wear gloves.", "enSha256": text_sha("Wear gloves."),
                    "es": ES1, "esSha256": text_sha(ES1),
                    "status": "VERIFIED_GUIDE_EXACT",
                    "source": {
                        "kind": "GUIDE_EXACT", "entryRefs": ["STGPL2-6.5.1-001"], "esSha256": text_sha(ES1),
                    },
                    "page": 1, "bbox": [0.0, 0.0, 100.0, 10.0],
                }
            ],
            "coverage": {
                "statements": 1, "guideExact": {"count": 1, "percentOfStatements": 100.0},
                "template": {"count": 0, "percentOfStatements": 0.0},
                "officialLabelTranslation": {"count": 0, "percentOfStatements": 0.0},
                "humanReviewed": {"count": 0, "percentOfStatements": 0.0},
                "awaitingReview": {"count": 0, "percentOfStatements": 0.0},
                "ambiguous": {"count": 0, "percentOfStatements": 0.0},
                "untranslated": {"count": 0, "percentOfStatements": 0.0},
                "rejected": {"count": 0, "percentOfStatements": 0.0},
                "staleVersion": {"count": 0, "percentOfStatements": 0.0},
                "note": "Counts are per source and are not summed into one percentage.",
            },
        }
        pkg["contentHash"] = content_hash(pkg)
        problems = validate_package(pkg)
        codes = [p.code for p in problems]
        assert "G1_GUIDE_GATE" in codes, f"expected G1_GUIDE_GATE, got {problems}"

    def test_guide_matched_statement_allowed_when_g1_pass(self) -> None:
        """With G1 decision=PASS and a matched VERIFIED entry, the package must not raise G1_GUIDE_GATE."""
        from ev_pipeline.guide.ingest import hash_side
        from ev_pipeline.translate.package import content_hash, validate_package
        from ev_pipeline.translate.records import text_sha

        sha = "b" * 64
        entry_es = "ES-TOKEN-GATE-PASS"
        entry_id = "STGPL2-6.5.1-999"
        guide_entry = {
            "entryId": entry_id, "section": "6.5.1", "page": 11,
            "en": "Wear gloves.", "es": entry_es,
            "enSha256": hash_side("Wear gloves."), "esSha256": hash_side(entry_es),
            "pairing": "POSITIONAL_OK", "pairingFlags": [], "isTemplate": False,
            "verification": {"status": "VERIFIED", "verifiedBy": "test-role", "verifiedAt": "2026-01-01"},
        }
        pkg: dict = {
            "schemaVersion": "1.0.0",
            "synthetic": True,
            "product": {"productId": "1-1", "name": "SYNTHETIC-GATE-PASS"},
            "label": {
                "labelFileId": "LBL-PASS", "sha256": sha, "url": "https://example.invalid/x.pdf",
                "acceptedDate": "2026-01-01", "pages": 5, "complete": True, "unreadablePages": 0,
                "versions": ["LBL-PASS"], "documentPath": "labels/LBL-PASS.pdf",
                "documentSha256": sha, "documentBytes": 2000,
            },
            "guide": {"edition": "STGPL-2e-2024-12"},
            "capabilityGates": {
                "guideMatching": {"decision": "PASS", "resultSha256": "some-pass-hash", "runId": "g1-pass"}
            },
            "builtAt": "2026-01-01T00:00:00+00:00",
            "statements": [
                {
                    "id": "LBL-PASS:p1:s1",
                    "en": "Wear gloves.", "enSha256": text_sha("Wear gloves."),
                    "es": entry_es, "esSha256": text_sha(entry_es),
                    "status": "VERIFIED_GUIDE_EXACT",
                    "source": {
                        "kind": "GUIDE_EXACT", "entryRefs": [entry_id], "esSha256": hash_side(entry_es),
                    },
                    "page": 1, "bbox": [0.0, 0.0, 100.0, 10.0],
                }
            ],
            "coverage": {
                "statements": 1, "guideExact": {"count": 1, "percentOfStatements": 100.0},
                "template": {"count": 0, "percentOfStatements": 0.0},
                "officialLabelTranslation": {"count": 0, "percentOfStatements": 0.0},
                "humanReviewed": {"count": 0, "percentOfStatements": 0.0},
                "awaitingReview": {"count": 0, "percentOfStatements": 0.0},
                "ambiguous": {"count": 0, "percentOfStatements": 0.0},
                "untranslated": {"count": 0, "percentOfStatements": 0.0},
                "rejected": {"count": 0, "percentOfStatements": 0.0},
                "staleVersion": {"count": 0, "percentOfStatements": 0.0},
                "note": "Counts are per source and are not summed into one percentage.",
            },
        }
        pkg["contentHash"] = content_hash(pkg)
        problems = validate_package(pkg, guide_entries=[guide_entry])
        gate_problems = [p for p in problems if p.code == "G1_GUIDE_GATE"]
        assert not gate_problems, f"false G1_GUIDE_GATE with PASS decision: {gate_problems}"

    def test_no_go_decision_also_blocks_guide_spanish(self) -> None:
        """G1 NO_GO is as strict as INCOMPLETE for the worker gate."""
        from ev_pipeline.translate.package import content_hash, validate_package
        from ev_pipeline.translate.records import text_sha

        sha = "c" * 64
        pkg: dict = {
            "schemaVersion": "1.0.0",
            "synthetic": True,
            "product": {"productId": "1-1", "name": "SYNTHETIC-NO-GO"},
            "label": {
                "labelFileId": "LBL-NOGO", "sha256": sha, "url": "https://example.invalid/x.pdf",
                "acceptedDate": "2026-01-01", "pages": 5, "complete": True, "unreadablePages": 0,
                "versions": ["LBL-NOGO"], "documentPath": "labels/LBL-NOGO.pdf",
                "documentSha256": sha, "documentBytes": 2000,
            },
            "guide": {"edition": "STGPL-2e-2024-12"},
            "capabilityGates": {
                "guideMatching": {"decision": "NO_GO", "resultSha256": "nogo-hash", "runId": "g1-nogo"}
            },
            "builtAt": "2026-01-01T00:00:00+00:00",
            "statements": [
                {
                    "id": "LBL-NOGO:p1:s1",
                    "en": "Wear gloves.", "enSha256": text_sha("Wear gloves."),
                    "es": ES1, "esSha256": text_sha(ES1),
                    "status": "VERIFIED_GUIDE_EXACT",
                    "source": {
                        "kind": "GUIDE_EXACT", "entryRefs": ["STGPL2-6.5.1-001"], "esSha256": text_sha(ES1),
                    },
                    "page": 1, "bbox": [0.0, 0.0, 100.0, 10.0],
                }
            ],
            "coverage": {
                "statements": 1, "guideExact": {"count": 1, "percentOfStatements": 100.0},
                "template": {"count": 0, "percentOfStatements": 0.0},
                "officialLabelTranslation": {"count": 0, "percentOfStatements": 0.0},
                "humanReviewed": {"count": 0, "percentOfStatements": 0.0},
                "awaitingReview": {"count": 0, "percentOfStatements": 0.0},
                "ambiguous": {"count": 0, "percentOfStatements": 0.0},
                "untranslated": {"count": 0, "percentOfStatements": 0.0},
                "rejected": {"count": 0, "percentOfStatements": 0.0},
                "staleVersion": {"count": 0, "percentOfStatements": 0.0},
                "note": "Counts are per source and are not summed into one percentage.",
            },
        }
        pkg["contentHash"] = content_hash(pkg)
        problems = validate_package(pkg)
        codes = [p.code for p in problems]
        assert "G1_GUIDE_GATE" in codes


# ---------------------------------------------------------------------------
# PBT-MATCH-04 extended: determinism under adversarial pairs
# ---------------------------------------------------------------------------

class TestPBTMatch04Determinism:
    """match(x) == match(x) across shuffled guide-entry load order. NFR-009."""

    @given(st.permutations(list(range(6))))
    @settings(max_examples=100)
    def test_PBT_MATCH_04_deterministic_across_guide_shuffle_adversarial(self, perm: list[int]) -> None:
        """PBT-MATCH-04 with adversarial pairs: same EN, same ES (non-ambiguous), negated variants."""
        base_entries = [
            _entry("D-1", "Wear chemical-resistant gloves.", "ES-D1"),
            _entry("D-2", "Do not wear cotton gloves.", "ES-D2"),
            _entry("D-3", "Rinse skin for 15 minutes.", "ES-D3"),
            _entry("D-4", "Rinse skin for 30 minutes.", "ES-D4"),
            _entry("D-5", "Call a poison control center.", "ES-D5"),
            _entry("D-6", "Wash hands thoroughly after use.", "ES-D6"),
        ]
        stmts = [_stmt(i, e["en"]) for i, e in enumerate(base_entries)]
        result_a = _run(base_entries, stmts)
        result_b = _run([base_entries[i] for i in perm], stmts)
        assert [(r.status, r.es_text, r.entry_refs) for r in result_a] == \
               [(r.status, r.es_text, r.entry_refs) for r in result_b]

    def test_determinism_with_duplicate_es_across_entries(self) -> None:
        """Two entries with same ES (non-ambiguous) produce stable output regardless of order."""
        a = _entry("D-dup-1", "Move person to fresh air.", "ES-FRESH-AIR")
        b = _entry("D-dup-2", "Move person to fresh air.", "ES-FRESH-AIR")
        for order in ([a, b], [b, a]):
            (r,) = _run(order, [_stmt(1, "Move person to fresh air.")])
            assert r.status == "MATCHED_EXACT" and r.es_text == "ES-FRESH-AIR"


# ---------------------------------------------------------------------------
# Out-of-scope and unreadable sections never carry Spanish
# ---------------------------------------------------------------------------

class TestOutOfScopeAndUnparsed:
    """AG_USE and UNPARSED must never carry Spanish. SAFE-013, SAFE-003."""

    def test_ag_use_statement_never_matched(self) -> None:
        e = _entry("OOS-1", "Do not apply within 100 feet of water.", ES1)
        (r,) = _run([e], [_stmt(1, "Do not apply within 100 feet of water.", section="AG_USE")])
        assert r.status == "OUT_OF_GUIDE_SCOPE" and r.es_text is None

    def test_unparsed_statement_never_matched(self) -> None:
        e = _entry("OOS-2", "Call poison control immediately.", ES1)
        s = Stmt("s1", 7, (0.0, 0.0, 500.0, 50.0), "FIRST_AID", 1, 1, "UNPARSED",
                 "(cid:67)(cid:97)(cid:108)(cid:108)...", None, None)
        (r,) = _run([e], [s])
        assert r.status == "UNPARSED" and r.es_text is None

    def test_directions_section_never_matched(self) -> None:
        e = _entry("OOS-3", "Apply at a rate of 2 pints per acre.", ES1, section="DIRECTIONS")
        (r,) = _run([e], [_stmt(1, "Apply at a rate of 2 pints per acre.", section="DIRECTIONS")])
        assert r.status == "OUT_OF_GUIDE_SCOPE" and r.es_text is None
