"""Annotation tooling tests (user requirements 3-5): row validation, page status, submission freezing, agreement metrics,
adjudication, gold construction and completeness validation.

Everything runs on synthetic data: English-only placeholder statements and opaque guide tokens. No Spanish is typed.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import pytest

G1 = Path(__file__).resolve().parents[2] / "benchmark" / "g1"
sys.path.insert(0, str(G1))
import agreement as AG  # noqa: E402
import annotation as AN  # noqa: E402
import gold as GD  # noqa: E402
import select_b as SB  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline.guide.ingest import hash_side  # noqa: E402


# --------------------------------------------------------------------------- fixtures
def gentry(eid: str, en: str, verified: bool = True) -> dict:
    es = f"es-token-{eid}"
    return {"entryId": eid, "section": "6.5.3", "page": 13, "en": en, "es": es, "enSha256": hash_side(en), "esSha256": hash_side(es), "isTemplate": False,
            "pairing": "POSITIONAL_OK", "pairingFlags": [],
            "verification": {"status": "VERIFIED" if verified else "NEEDS_MANUAL", "verifiedBy": "ES-reviewer" if verified else None, "verifiedAt": "2026-02-01" if verified else None}}


GUIDE_ENTRIES = [
    gentry("G-1", "Call a doctor immediately."),
    gentry("G-2", "Rinse the skin with water."),
    gentry("G-SPAN", "Wear gloves. Do not reuse them."),
    gentry("G-3", "Move person to fresh air.", verified=False),
]


def lab(i: int, pages: int = 3, sig: str = "WARNING") -> dict:
    lid = f"{100 + i:06d}-{i + 1:05d}-20250101"
    return {"labelFileId": lid, "labelRegNo": f"{100 + i}-{i + 1}", "productId": f"{100 + i}-{i + 1}", "queryRegNo": f"{100 + i}-{i + 1}", "acceptedDate": "2025-01-01",
            "pdffile": f"{lid}.pdf", "pdfSha256": "ab" * 32, "pages": pages, "sourceUrl": "https://example.invalid/x.pdf", "_sig": sig}


@pytest.fixture()
def env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(AN, "ANN", tmp_path / "annotation")
    monkeypatch.setattr(AN, "GOLD", tmp_path / "gold")
    monkeypatch.setattr(AN, "CORPUS", tmp_path / "corpus")
    monkeypatch.setattr(AN, "GUIDE_DIR", tmp_path / "guide")
    monkeypatch.setattr(VD, "REPORTS", tmp_path / "reports")
    monkeypatch.setattr(SB, "OUT", tmp_path / "review" / "sel.json")
    (tmp_path / "corpus").mkdir()
    (tmp_path / "guide").mkdir()
    (tmp_path / "guide" / "entries.json").write_text(json.dumps({"entries": GUIDE_ENTRIES}), encoding="utf-8")
    (tmp_path / "guide" / "source.json").write_text(json.dumps({"sha256": "cd" * 32}), encoding="utf-8")
    labels = [lab(i) for i in range(3)]
    monkeypatch.setattr(AN, "frozen_labels", lambda: labels)
    monkeypatch.setattr("freeze.check", lambda *a, **k: [])
    (tmp_path / "corpus" / "FROZEN.json").write_text(json.dumps({"contentSha256": "ef" * 32}), encoding="utf-8")
    return type("Env", (), {"root": tmp_path, "labels": labels, "guide": AN.Guide(GUIDE_ENTRIES)})


def write_stmts(reviewer: str, label: dict, rows: list[dict], pages: dict[int, str] | None = None, signal: str = "WARNING") -> Path:
    AN.make_package(reviewer, label)
    d = AN.package_dir(reviewer, label["labelFileId"])
    with (d / "statements.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, AN.STATEMENT_FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in AN.STATEMENT_FIELDS})
    with (d / "pages.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(AN.PAGE_FIELDS)
        for pg in range(1, label["pages"] + 1):
            w.writerow([pg, (pages or {}).get(pg, ""), ""])
    with (d / "label_review.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(AN.LABEL_REVIEW_FIELDS)
        w.writerow([signal, "2" if signal != "NONE_PRINTED" else "", ""])
    return d


def row(page: int, text: str, section: str = "FIRST_AID", elig: str = "ELIGIBLE", entry: str = "", ms: str | None = None, **kw) -> dict:
    ms = ms or ("GUIDE_EXACT" if entry else "NO_GUIDE_EQUIVALENT" if elig == "ELIGIBLE" else "NOT_APPLICABLE")
    return {"pdf_page": str(page), "section": section, "eligibility": elig, "english_text": text, "guide_entry_id": entry, "match_status": ms,
            "reviewer_decision": "NEEDS_ADJUDICATION" if elig == "AMBIGUOUS" else "CONFIRMED", **kw}


GOOD_PAGES = {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "NO_ELIGIBLE"}


def good_rows() -> list[dict]:
    return [
        row(2, "Call a doctor immediately.", entry="G-1"),
        row(2, "Product specific advice that the guide lacks."),
        row(2, "Wear gloves.", entry="G-SPAN", ms="GUIDE_SPAN"),
        row(2, "Do not reuse them.", entry="G-SPAN", ms="GUIDE_SPAN"),
        row(2, "Marketing text about yields.", section="OTHER", elig="INELIGIBLE"),
    ]


def issues(env, rows: list[dict], pages: dict[int, str] | None = None, reviewer: str = "reviewer-a") -> list[dict]:
    write_stmts(reviewer, env.labels[0], rows, pages or GOOD_PAGES)
    return AN.load_package(reviewer, env.labels[0], env.guide)["issues"]


def codes(iss: list[dict]) -> set[str]:
    return {i["code"] for i in iss if i["level"] == "ERROR"}


# --------------------------------------------------------------------------- package creation
def test_packages_start_empty_and_never_contain_statements(env) -> None:
    for l in env.labels:
        AN.make_package("reviewer-a", l)
    d = AN.package_dir("reviewer-a", env.labels[0]["labelFileId"])
    assert (d / "statements.csv").read_text(encoding="utf-8-sig").strip() == ",".join(AN.STATEMENT_FIELDS)
    pages = AN.read_pages(d / "pages.csv")[0]
    assert len(pages) == 3 and all(p["page_status"] == "" for p in pages)
    meta = json.loads((d / "label.json").read_text(encoding="utf-8"))
    assert meta["labelRegNo"] == env.labels[0]["labelRegNo"] and meta["labelVersion"] == "2025-01-01" and meta["pdfSha256"]
    assert "statement" not in json.dumps(meta).lower().replace("statements.csv", "")


def test_make_package_never_overwrites_human_work(env) -> None:
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES)
    before = (AN.package_dir("reviewer-a", env.labels[0]["labelFileId"]) / "statements.csv").read_bytes()
    assert "kept" in AN.make_package("reviewer-a", env.labels[0])
    assert (AN.package_dir("reviewer-a", env.labels[0]["labelFileId"]) / "statements.csv").read_bytes() == before


# --------------------------------------------------------------------------- row rules
def test_a_good_package_has_no_errors(env) -> None:
    assert [i for i in issues(env, good_rows()) if i["level"] in ("ERROR", "PENDING")] == []


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (lambda r: r.update(section="FIRST_AIDE"), "SECTION"),
        (lambda r: r.update(pdf_page="99"), "PAGE"),
        (lambda r: r.update(eligibility="MAYBE"), "ELIGIBILITY"),
        (lambda r: r.update(english_text=""), "TEXT"),
        (lambda r: r.update(route="LEGS"), "ROUTE"),
        (lambda r: r.update(section="AG_USE"), "ELIGIBLE_SECTION"),
        (lambda r: r.update(match_status="NOT_APPLICABLE", guide_entry_id=""), "MATCH_STATUS"),
        (lambda r: r.update(guide_entry_id="G-NOPE"), "ENTRY_UNKNOWN"),
        (lambda r: r.update(english_text="Rinse the skin with water.", guide_entry_id="G-1"), "EXACT_CLAIM_FALSE"),
        (lambda r: r.update(reviewer_decision="MAYBE"), "DECISION"),
        (lambda r: r.update(list_header_row="7"), "LIST_HEADER"),
    ],
)
def test_row_rule_violations_are_reported(env, mutate, code: str) -> None:
    rows = good_rows()
    mutate(rows[0])
    assert code in codes(issues(env, rows))


def test_missed_exact_equivalent_is_flagged(env) -> None:
    rows = good_rows() + [row(2, "Rinse the skin with water.")]  # guide has G-2 for exactly this
    assert "MISSED_EQUIVALENT" in codes(issues(env, rows))


def test_missed_span_is_flagged(env) -> None:
    rows = [row(2, "Wear gloves."), row(2, "Do not reuse them.")]
    assert "MISSED_SPAN" in codes(issues(env, rows, {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "NO_ELIGIBLE"}))


def test_incomplete_span_is_flagged(env) -> None:
    rows = [row(2, "Wear gloves.", entry="G-SPAN", ms="GUIDE_SPAN")]
    assert "SPAN_INCOMPLETE" in codes(issues(env, rows))


def test_ineligible_rows_cannot_carry_guide_matches(env) -> None:
    rows = good_rows()
    rows[4].update(guide_entry_id="G-1", match_status="GUIDE_EXACT")
    assert "INELIGIBLE_MATCH" in codes(issues(env, rows))


def test_ambiguous_rows_must_be_marked_for_adjudication(env) -> None:
    rows = good_rows()
    rows[1].update(eligibility="AMBIGUOUS", reviewer_decision="CONFIRMED")
    assert "AMBIGUOUS_DECISION" in codes(issues(env, rows))


def test_unverified_guide_entry_is_allowed_in_rows_but_blocks_the_guide_check(env) -> None:
    rows = good_rows() + [row(2, "Move person to fresh air.", entry="G-3")]
    assert codes(issues(env, rows)) == set()


# --------------------------------------------------------------------------- page status
def test_every_page_must_have_a_status(env) -> None:
    iss = issues(env, good_rows(), {1: "EPA_LETTER", 2: "HAS_ELIGIBLE"})
    assert any(i["code"] == "PAGE_UNREVIEWED" and i["level"] == "PENDING" for i in iss)


def test_page_status_must_agree_with_rows(env) -> None:
    assert "PAGE_NO_ROWS" in codes(issues(env, good_rows(), {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "HAS_ELIGIBLE"}))
    assert "PAGE_HAS_ROWS" in codes(issues(env, good_rows(), {1: "EPA_LETTER", 2: "NO_ELIGIBLE", 3: "NO_ELIGIBLE"}))


def test_unreadable_page_blocks_completion(env) -> None:
    iss = issues(env, good_rows(), {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "UNREADABLE"})
    assert any(i["code"] == "PAGE_UNREADABLE" and i["level"] == "PENDING" for i in iss)


def test_signal_word_must_be_recorded_and_valid(env) -> None:
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES, signal="")
    st = AN.load_package("reviewer-a", env.labels[0], env.guide)
    assert any(i["code"] == "SIGNAL_PENDING" for i in st["issues"])
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES, signal="SEVERE")
    assert "SIGNAL_WORD" in codes(AN.load_package("reviewer-a", env.labels[0], env.guide)["issues"])


# --------------------------------------------------------------------------- submission
def test_submit_requires_attestation_and_a_clean_package(env) -> None:
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES)
    assert AN.submit("reviewer-a", env.labels[0], env.guide, attest=False)
    write_stmts("reviewer-a", env.labels[0], [row(2, "x", section="NOPE")], GOOD_PAGES)
    assert AN.submit("reviewer-a", env.labels[0], env.guide, attest=True)
    assert not (AN.package_dir("reviewer-a", env.labels[0]["labelFileId"]) / "SUBMISSION.json").exists()


def test_submit_refuses_an_empty_package(env) -> None:
    AN.make_package("reviewer-a", env.labels[0])
    assert AN.submit("reviewer-a", env.labels[0], env.guide, attest=True)


def test_submission_freezes_the_package_and_edits_are_detected(env) -> None:
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES)
    assert AN.submit("reviewer-a", env.labels[0], env.guide, attest=True, today="2026-03-01") == []
    st = AN.load_package("reviewer-a", env.labels[0], env.guide)
    assert st["status"] == "SUBMITTED" and st["submission"]["attestation"]["attested"] is True
    d = AN.package_dir("reviewer-a", env.labels[0]["labelFileId"])
    with (d / "statements.csv").open("a", encoding="utf-8", newline="") as fh:
        fh.write("2,FIRST_AID,ELIGIBLE,Sneaky late edit.,,,,NO_GUIDE_EQUIVALENT,CONFIRMED,\n")
    assert AN.load_package("reviewer-a", env.labels[0], env.guide)["status"] == "SUBMITTED_THEN_CHANGED"
    assert "kept (submitted)" == AN.make_package("reviewer-a", env.labels[0])


# --------------------------------------------------------------------------- agreement
def r(page: int, text: str, elig: str = "ELIGIBLE", section: str = "FIRST_AID", entry: str = "") -> dict:
    return {"pdf_page": str(page), "english_text": text, "eligibility": elig, "section": section, "guide_entry_id": entry, "_n": "1"}


def test_kappa_known_values() -> None:
    assert AG.kappa([("a", "a")] * 5 + [("b", "b")] * 5) == 1.0
    k = AG.kappa([("a", "a"), ("a", "a"), ("a", "b"), ("b", "a"), ("b", "b"), ("b", "b")])
    assert k == pytest.approx(1 / 3)
    assert AG.kappa([]) is None
    assert AG.kappa([("a", "a"), ("a", "a")]) is None  # chance agreement = 1: undefined, not reported as perfect


def test_alignment_pairs_by_page_and_normalized_text_and_reports_boundary_differences() -> None:
    a = [r(2, "Call a doctor."), r(2, "Wear gloves. Do not reuse them."), r(3, "Only A.")]
    b = [r(2, "call a doctor"), r(2, "Wear gloves."), r(2, "Do not reuse them.")]
    pairs = AG.align(a, b)
    matched = [(x["english_text"], y["english_text"]) for x, y in pairs if x and y]
    assert matched == [("Call a doctor.", "call a doctor")]
    c = AG.compare_label(a, b)
    assert c["matched"] == 1 and c["onlyA"] == 2 and c["onlyB"] == 2
    assert c["boundary"]["jaccard"] == pytest.approx(1 / 5)


def test_page_break_statements_still_align() -> None:
    assert [(x is not None, y is not None) for x, y in AG.align([r(2, "Split across pages.")], [r(3, "Split across pages.")])] == [(True, True)]


def test_compare_label_known_agreement_values() -> None:
    a = [r(2, "s1", entry="G-1"), r(2, "s2", section="PPE"), r(2, "s3", entry="G-2"), r(2, "s4", elig="INELIGIBLE", section="OTHER")]
    b = [r(2, "s1", entry="G-1"), r(2, "s2", section="FIRST_AID"), r(2, "s3", entry="G-1"), r(2, "s4", elig="ELIGIBLE", section="FIRST_AID")]
    c = AG.compare_label(a, b)
    assert c["matched"] == 4 and c["onlyA"] == c["onlyB"] == 0
    assert c["eligibility"]["raw"] == 0.75 and c["section"]["raw"] == 0.5
    assert c["guideEntry"]["n"] == 3 and c["guideEntry"]["raw"] == pytest.approx(2 / 3)  # only statements both reviewers called ELIGIBLE
    assert AG.issue_types(a[1], b[1]) == ["SECTION"] and AG.issue_types(a[2], b[2]) == ["GUIDE_MATCH"] and AG.issue_types(a[3], b[3]) == ["ELIGIBILITY", "SECTION"]


def test_adjudication_is_needed_for_any_difference_or_ambiguity() -> None:
    same = r(2, "x")
    assert not AG.needs_adjudication(same, dict(same), True)
    assert AG.needs_adjudication(same, None, True) and AG.needs_adjudication(None, same, True)
    assert AG.needs_adjudication(same, {**same, "section": "PPE"}, True)
    assert AG.needs_adjudication({**same, "eligibility": "AMBIGUOUS"}, None, False)
    assert not AG.needs_adjudication(r(2, "x", elig="INELIGIBLE"), None, True)


# --------------------------------------------------------------------------- gold construction
def test_gold_from_single_reviewer_has_required_fields_and_derived_values(env) -> None:
    rows = good_rows()
    rows.insert(1, row(2, "Do not give any liquid. Use 15-20 minutes.", route="SWALLOWED"))
    write_stmts("reviewer-a", env.labels[0], rows, GOOD_PAGES)
    st = AN.load_package("reviewer-a", env.labels[0], env.guide)
    gold, probs = GD.build_label_gold(env.labels[0], st["rows"], None, [], env.guide)
    assert probs == [] and len(gold) == 5  # the INELIGIBLE row is not gold
    g = next(x for x in gold if x["text"].startswith("Do not give"))
    assert g["hasNegation"] is True and g["numbers"] == ["15", "20"] and g["route"] == "SWALLOWED"
    assert {"goldId", "labelFileId", "labelRegNo", "labelVersion", "page", "section", "text", "eligibility", "goldGuideEntryId", "matchStatus", "reviewerDecision", "notes"} <= set(g)
    assert g["labelRegNo"] == env.labels[0]["labelRegNo"] and g["labelVersion"] == "2025-01-01"
    assert next(x for x in gold if x["text"] == "Wear gloves.")["goldMatchType"] == "SPAN"


def test_gold_never_contains_a_statement_the_human_did_not_type(env) -> None:
    write_stmts("reviewer-a", env.labels[0], good_rows(), GOOD_PAGES)
    st = AN.load_package("reviewer-a", env.labels[0], env.guide)
    gold, _ = GD.build_label_gold(env.labels[0], st["rows"], None, [], env.guide)
    typed = {x["english_text"] for x in st["rows"]}
    assert {g["text"] for g in gold} <= typed


def test_ambiguous_row_blocks_gold_until_adjudicated(env) -> None:
    rows = good_rows() + [row(2, "Might be a safety statement.", elig="AMBIGUOUS")]
    write_stmts("reviewer-a", env.labels[0], rows, GOOD_PAGES)
    st = AN.load_package("reviewer-a", env.labels[0], env.guide)
    gold, probs = GD.build_label_gold(env.labels[0], st["rows"], None, [], env.guide)
    assert gold == [] and any("unresolved" in p for p in probs)
    adj = [{k: "" for k in GD.ADJ_FIELDS} | {"label_file_id": env.labels[0]["labelFileId"], "row_ref_a": "6", "row_ref_b": "", "decision": "CUSTOM",
           "final_eligibility": "INELIGIBLE", "adjudicator_role": "adjudicator", "adjudicated_on": "2026-03-02"}]
    gold, probs = GD.build_label_gold(env.labels[0], st["rows"], None, adj, env.guide)
    assert probs == [] and "Might be a safety statement." not in {g["text"] for g in gold}
    adj[0].update(final_eligibility="ELIGIBLE", final_section="PRECAUTIONARY", final_match_status="NO_GUIDE_EQUIVALENT")
    gold, probs = GD.build_label_gold(env.labels[0], st["rows"], None, adj, env.guide)
    assert probs == [] and next(g for g in gold if g["text"] == "Might be a safety statement.")["reviewerDecision"] == "ADJUDICATED"


def test_adjudication_decision_needs_role_and_date(env) -> None:
    assert GD.validate_adjudication_row({k: "" for k in GD.ADJ_FIELDS} | {"decision": "ACCEPT_A", "adjudicator_role": "friend", "adjudicated_on": "soon", "row_ref_a": "1"})
    assert not GD.validate_adjudication_row({k: "" for k in GD.ADJ_FIELDS} | {"decision": "ACCEPT_A", "adjudicator_role": "PO", "adjudicated_on": "2026-03-02", "row_ref_a": "1"})


def test_double_annotation_disagreements_must_be_adjudicated_and_the_decision_is_applied(env) -> None:
    a_rows = [row(2, "Call a doctor immediately.", entry="G-1"), row(2, "Shared statement with no guide entry.")]
    b_rows = [row(2, "Call a doctor immediately.", entry="G-1"), row(2, "Shared statement with no guide entry.", section="PPE")]
    write_stmts("reviewer-a", env.labels[0], a_rows, {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "NO_ELIGIBLE"})
    write_stmts("reviewer-b", env.labels[0], b_rows, {1: "EPA_LETTER", 2: "HAS_ELIGIBLE", 3: "NO_ELIGIBLE"})
    a = AN.load_package("reviewer-a", env.labels[0], env.guide)["rows"]
    b = AN.load_package("reviewer-b", env.labels[0], env.guide)["rows"]
    gold, probs = GD.build_label_gold(env.labels[0], a, b, [], env.guide)
    assert gold == [] and any("unresolved" in p for p in probs)
    items = GD.pending_items(env.labels[0]["labelFileId"], a, b)
    assert len(items) == 1 and items[0]["issue_types"] == "SECTION"
    adj = [{k: "" for k in GD.ADJ_FIELDS} | items[0] | {"decision": "ACCEPT_B", "adjudicator_role": "adjudicator", "adjudicated_on": "2026-03-02"}]
    gold, probs = GD.build_label_gold(env.labels[0], a, b, adj, env.guide)
    assert probs == [] and {g["text"]: g["section"] for g in gold}["Shared statement with no guide entry."] == "PPE"
    assert all(g["reviewer"] == "B" for g in gold)


def test_statement_missed_by_one_reviewer_needs_adjudication(env) -> None:
    a_rows = [row(2, "Call a doctor immediately.", entry="G-1")]
    b_rows = a_rows + [row(2, "Extra statement only B found.")]
    write_stmts("reviewer-a", env.labels[0], a_rows, GOOD_PAGES)
    write_stmts("reviewer-b", env.labels[0], b_rows, GOOD_PAGES)
    a, b = (AN.load_package(x, env.labels[0], env.guide)["rows"] for x in ("reviewer-a", "reviewer-b"))
    items = GD.pending_items(env.labels[0]["labelFileId"], a, b)
    assert [i["issue_types"] for i in items] == ["BOUNDARY"] and items[0]["row_ref_a"] == ""


def test_sync_adjudication_sheet_never_alters_filled_rows(env) -> None:
    it = {"label_file_id": "L", "row_ref_a": "1", "row_ref_b": "2", "issue_types": "SECTION", "a_summary": "a", "b_summary": "b"}
    assert GD.sync_adjudication_sheet([it], {"L": "aa"}, {"L": "bb"}) == 1
    p = GD.adj_path()
    rows = list(csv.DictReader(p.open(encoding="utf-8-sig")))
    rows[0]["decision"], rows[0]["adjudicator_role"], rows[0]["adjudicated_on"] = "ACCEPT_A", "PO", "2026-03-02"
    with p.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, GD.ADJ_FIELDS)
        w.writeheader()
        w.writerows(rows)
    assert GD.sync_adjudication_sheet([it, {**it, "row_ref_a": "3"}], {}, {}) == 1
    out = list(csv.DictReader(p.open(encoding="utf-8-sig")))
    assert out[0]["decision"] == "ACCEPT_A" and len(out) == 2


# --------------------------------------------------------------------------- reviewer B selection
def test_reviewer_b_selection_is_deterministic_stratified_and_covers_all_attributes() -> None:
    labels = json.loads((G1 / "corpus" / "manifest.json").read_text(encoding="utf-8"))["labels"]
    s1, s2 = SB.select(labels), SB.select(list(reversed(labels)))
    assert s1 == s2 and len(s1["selected"]) >= SB.MIN_LABELS
    covered = set().union(*(set(s1["attributes"][i]) for i in s1["selected"]))
    assert covered == set(s1["universe"])
    assert set(s1["selected"]).isdisjoint(s1["extensionOrder"]) and len(s1["selected"]) + len(s1["extensionOrder"]) == 20


# --------------------------------------------------------------------------- completeness validation
def ready_all(env, submit_b: bool = False) -> None:
    for l in env.labels:
        write_stmts("reviewer-a", l, good_rows(), GOOD_PAGES)
        assert AN.submit("reviewer-a", l, env.guide, attest=True, today="2026-03-01") == []


def test_a_check_that_examined_nothing_is_pending_not_pass(env) -> None:
    for l in env.labels:
        AN.make_package("reviewer-a", l)
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [], "extensionOrder": []}), encoding="utf-8")
    st = {c["id"]: c["status"] for c in VD.validate(write=False)["checks"]}
    for cid in ("rows-valid", "guide-verified", "attestations", "adjudication", "gold-files"):
        assert st[cid] == "PENDING", cid


def test_validate_reports_pending_when_nothing_is_annotated_and_coverage_is_not_computable(env) -> None:
    for l in env.labels:
        AN.make_package("reviewer-a", l)
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [env.labels[0]["labelFileId"]], "extensionOrder": []}), encoding="utf-8")
    ctx = VD.validate(write=False)
    assert ctx["complete"] is False
    st = {c["id"]: c["status"] for c in ctx["checks"]}
    assert st["a-submitted"] == "PENDING" and st["page-status"] == "PENDING" and st["reviewer-b"] == "PENDING" and st["signal-words"] == "PENDING"
    assert ctx["agreement"]["status"] == "NOT_COMPUTABLE" and "percentAgreement" not in ctx["agreement"]


def test_validate_never_completes_without_reviewer_b_even_if_a_is_perfect(env) -> None:
    ready_all(env)
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [env.labels[0]["labelFileId"]], "extensionOrder": [env.labels[1]["labelFileId"]]}), encoding="utf-8")
    ctx = VD.validate(write=False)
    st = {c["id"]: c["status"] for c in ctx["checks"]}
    assert st["a-submitted"] == "PASS" and st["page-status"] == "PASS" and st["rows-valid"] == "PASS" and st["reviewer-b"] == "PENDING"
    assert ctx["complete"] is False


def test_validate_detects_a_post_submission_edit(env) -> None:
    ready_all(env)
    d = AN.package_dir("reviewer-a", env.labels[1]["labelFileId"])
    with (d / "statements.csv").open("a", encoding="utf-8", newline="") as fh:
        fh.write("2,FIRST_AID,ELIGIBLE,Late edit.,,,,NO_GUIDE_EQUIVALENT,CONFIRMED,\n")
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [], "extensionOrder": []}), encoding="utf-8")
    ctx = VD.validate(write=False)
    assert {c["id"]: c["status"] for c in ctx["checks"]}["a-submitted"] == "FAIL"


def test_validate_flags_gold_that_was_hand_edited(env) -> None:
    ready_all(env)
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [], "extensionOrder": []}), encoding="utf-8")
    ctx = VD.run_checks(VD.collect())
    for lid, g in ctx["goldExpected"].items():
        AN.write_gold(lid, g["rows"])
    p = AN.GOLD / f"{env.labels[0]['labelFileId']}.jsonl"
    p.write_text(p.read_text(encoding="utf-8").replace("Call a doctor", "Call the doctor"), encoding="utf-8")
    st = {c["id"]: c["status"] for c in VD.validate(write=False)["checks"]}
    assert st["gold-files"] == "FAIL"


def test_guide_check_blocks_while_a_referenced_entry_is_unverified(env) -> None:
    for l in env.labels:
        write_stmts("reviewer-a", l, good_rows() + [row(2, "Move person to fresh air.", entry="G-3")], GOOD_PAGES)
        assert AN.submit("reviewer-a", l, env.guide, attest=True, today="2026-03-01") == []
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [], "extensionOrder": []}), encoding="utf-8")
    ctx = VD.validate(write=False)
    gv = next(c for c in ctx["checks"] if c["id"] == "guide-verified")
    assert gv["status"] == "PENDING" and any("G-3" in i for i in gv["items"])


def test_full_happy_path_is_complete_only_after_b_agreement_and_gold_import(env) -> None:
    labels = env.labels
    for l in labels:
        write_stmts("reviewer-a", l, good_rows(), GOOD_PAGES)
        assert AN.submit("reviewer-a", l, env.guide, attest=True, today="2026-03-01") == []
    write_stmts("reviewer-b", labels[0], good_rows(), GOOD_PAGES)
    assert AN.submit("reviewer-b", labels[0], env.guide, attest=True, today="2026-03-02") == []
    (env.root / "review").mkdir()
    SB.OUT.write_text(json.dumps({"selected": [labels[0]["labelFileId"]], "extensionOrder": []}), encoding="utf-8")
    ctx = VD.run_checks(VD.collect())
    ag = ctx["agreement"]
    assert ag["labelsDoubleAnnotated"] == [labels[0]["labelFileId"]] and ag["fractionOfAEligibleDoubleAnnotated"] == pytest.approx(1 / 3)
    assert ag["pooled"]["guideEntry"]["rawAgreement"] == 1.0 and any("at least 4" in x for x in ag["reasonsIncomplete"])
    assert ag["status"] == "PENDING" and ag["percentAgreement"] == 1.0
    assert VD.validate(write=False)["complete"] is False  # < 4 labels is a hard stop, whatever the agreement says
