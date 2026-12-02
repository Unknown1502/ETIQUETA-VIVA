"""N12: the extraction cache must never hand one label the extraction of another. SYNTHETIC PDFs, users and Spanish placeholders only.

An extraction embeds its label file id (every item id is prefixed with it, and every statement's provenance names it), so the cache identity is
(label file id, PDF SHA-256), validated on every read. Before the fix the cache was keyed by SHA-256 alone: after two labels with identical bytes were
ingested, the first label was served the second one's extraction. Nothing here touches the matcher, the segmenter or any threshold.
"""
# ruff: noqa: E501

from __future__ import annotations

import dataclasses
import json
from typing import Any

import pytest
from pdfgen import make_pdf
from test_service_workflow import ES12, LABEL, PAGE, ingest, qualify, request_for
from test_service_workflow import env as workflow_env  # noqa: F401  (a pytest fixture, found by name and wrapped below)

from ev_pipeline.extract.label import extract_label
from ev_pipeline.util import sha256_bytes
from ev_service.domain import DomainError

LABEL_A, LABEL_B = "SYN-400001-00001-20260101", "SYN-400002-00001-20260101"
TEXT = "Do not enter the treated area for 12 hours."
PDF = make_pdf([PAGE])
SHA = sha256_bytes(PDF)


@pytest.fixture(name="env")
def _env(request: pytest.FixtureRequest) -> Any:
    return request.getfixturevalue("workflow_env")


def two_labels(env: Any, *, product_b: str = "1-1") -> Any:
    """The same bytes under two label ids (A first, then B). `ingest` helper pins the product id, so B optionally gets its own."""
    app, _, _, u = env
    assert ingest(u["adm"], PDF, LABEL_A).status_code == 201
    if product_b == "1-1":
        assert ingest(u["adm"], PDF, LABEL_B).status_code == 201
    else:
        q = f"labelFileId={LABEL_B}&productId={product_b}&productName=OTHER%20PRODUCT&synthetic=true&aliases={product_b}&acceptedDate=2026-01-01"
        r = u["adm"].c.post(f"/api/labels?{q}", content=PDF, headers={"X-CSRF-Token": u["adm"].csrf, "Content-Type": "application/pdf"})
        assert r.status_code == 201, r.text
    return app.state.review


def request_on(app: Any, u: dict[str, Any], label: str, text: str) -> str:
    """An assignment on `label` (the shared `request_for` helper reads statement ids from the default label only)."""
    qualify(app, u, "trans", "translator")
    qualify(app, u, "appr", "reviewer")
    statement = next(s["id"] for s in u["adm"].get(f"/api/labels/{label}/statements").json()["statements"] if s["en"] == text)
    r = u["adm"].post("/api/translation-requests", {"labelFileId": label, "statementId": statement, "translator": "trans", "reviewer": "appr"})
    assert r.status_code == 201, r.text
    return str(r.json()["requestId"])


def ids(ex: Any) -> list[str]:
    return [i.item_id for i in ex.items]


# ------------------------------------------------------------------ the defect, reproduced
def test_identical_bytes_under_two_label_ids_give_each_label_its_own_extraction(env) -> None:
    review = two_labels(env)
    a, b = review.extraction(LABEL_A), review.extraction(LABEL_B)
    assert a.label_file_id == LABEL_A and b.label_file_id == LABEL_B
    assert a.sha256 == b.sha256 == SHA
    assert all(i.startswith(f"{LABEL_A}:") for i in ids(a)) and all(i.startswith(f"{LABEL_B}:") for i in ids(b))
    assert a is not b  # label-specific output is never shared between labels


def test_a_submission_made_on_label_a_survives_the_ingest_of_an_identical_label_b(env) -> None:
    """The user-visible symptom: ingest A, submit and approve on A, ingest B (same bytes), look at A again."""
    app, _, _, u = env
    assert ingest(u["adm"], PDF, LABEL_A).status_code == 201
    rid = request_on(app, u, LABEL_A, TEXT)
    sub = u["trans"].post("/api/submissions", {"requestId": rid, "esText": ES12}).json()["submissionId"]
    assert u["appr"].post(f"/api/submissions/{sub}/decision", {"decision": "approve"}).status_code == 200
    assert ingest(u["adm"], PDF, LABEL_B).status_code == 201  # identical bytes, different label id
    rows = {r["en"]: r for r in u["trans"].get(f"/api/labels/{LABEL_A}/statements").json()["statements"]}
    assert rows[TEXT]["status"] == "HUMAN_REVIEWED" and rows[TEXT]["id"].startswith(f"{LABEL_A}:")  # still matched, still A's id
    pkg = u["pub"].post(f"/api/labels/{LABEL_A}/package")
    assert pkg.status_code == 200 and pkg.json()["coverage"]["humanReviewed"]["count"] == 1


# ------------------------------------------------------------------ no provenance crosses labels or products
def test_no_source_provenance_leaks_from_one_label_or_product_to_the_other(env) -> None:
    app, _, _, u = env
    review = two_labels(env, product_b="9-9")
    for own, other in ((LABEL_A, LABEL_B), (LABEL_B, LABEL_A)):
        body = json.dumps(u["trans"].get(f"/api/labels/{own}/statements").json())
        assert other not in body, (own, other)
        assert all(i.startswith(f"{own}:") for i in ids(review.extraction(own)))
    built = u["pub"].post(f"/api/labels/{LABEL_A}/package")
    pkg = json.loads(app.state.con.execute("SELECT body FROM packages WHERE content_hash=?", (built.json()["contentHash"],)).fetchone()["body"])
    assert LABEL_B not in json.dumps(pkg) and pkg["label"]["labelFileId"] == LABEL_A and all(s["id"].startswith(f"{LABEL_A}:") for s in pkg["statements"])


# ------------------------------------------------------------------ cache identity and validation
def test_the_same_label_with_the_same_hash_is_served_from_the_cache_and_is_idempotent(env) -> None:
    app, _, _, u = env
    review = two_labels(env)
    first = review.extraction(LABEL_A)
    assert review.extraction(LABEL_A) is first  # a genuine hit: same identity, same bytes
    assert ingest(u["adm"], PDF, LABEL_A).status_code == 201  # re-ingesting the identical file changes nothing
    again = review.extraction(LABEL_A)
    assert ids(again) == ids(first) and again.sha256 == SHA and again.label_file_id == LABEL_A


def test_the_same_label_with_a_changed_hash_is_refused_and_a_stale_recorded_hash_never_serves_the_old_extraction(env) -> None:
    app, _, _, u = env
    review = two_labels(env)
    review.extraction(LABEL_A)
    changed = make_pdf([PAGE + ["An extra line."]])
    assert ingest(u["adm"], changed, LABEL_A).status_code == 409  # label files are immutable
    assert review.extraction(LABEL_A).sha256 == SHA
    app.state.con.execute("UPDATE labels SET sha256=? WHERE label_file_id=?", ("0" * 64, LABEL_A))  # the recorded hash no longer matches the stored file
    with pytest.raises(DomainError) as refusal:
        review.extraction(LABEL_A)  # the cached extraction of the OLD hash must not be returned for the new identity
    assert refusal.value.status == 500


def test_a_cache_entry_with_the_wrong_embedded_label_id_is_rejected_evicted_and_rebuilt(env) -> None:
    review = two_labels(env)
    review.extraction(LABEL_A)
    review._ex_cache[(LABEL_A, SHA)] = extract_label(PDF, LABEL_B)  # poisoned: B's extraction under A's key
    served = review.extraction(LABEL_A)
    assert served.label_file_id == LABEL_A and all(i.startswith(f"{LABEL_A}:") for i in ids(served))
    assert review._ex_cache[(LABEL_A, SHA)] is served  # the bad entry was replaced, not kept


def test_entries_with_a_wrong_hash_or_wrong_item_ids_are_rejected_too(env) -> None:
    review = two_labels(env)
    good = review.extraction(LABEL_A)
    review._ex_cache[(LABEL_A, SHA)] = dataclasses.replace(good, sha256="f" * 64)
    assert review.extraction(LABEL_A).sha256 == SHA
    review._ex_cache[(LABEL_A, SHA)] = dataclasses.replace(good, label_file_id=LABEL_B)  # right items, wrong embedded label id
    served = review.extraction(LABEL_A)
    assert served.label_file_id == LABEL_A and served is not review._ex_cache.get((LABEL_B, SHA))
    bent = list(good.items)
    bent[0] = dataclasses.replace(bent[0], item_id=f"{LABEL_B}:p1:s0")
    review._ex_cache[(LABEL_A, SHA)] = dataclasses.replace(good, items=bent)
    served = review.extraction(LABEL_A)
    assert all(i.startswith(f"{LABEL_A}:") for i in ids(served)) and ids(served) == ids(good)


def test_an_entry_can_never_be_stored_under_the_wrong_identity(env) -> None:
    review = two_labels(env)
    with pytest.raises(DomainError) as refusal:
        review._store_extraction(LABEL_A, SHA, extract_label(PDF, LABEL_B))
    assert refusal.value.status == 500 and (LABEL_A, SHA) in review._ex_cache and review._ex_cache[(LABEL_A, SHA)].label_file_id == LABEL_A
    with pytest.raises(DomainError):
        review._store_extraction(LABEL_A, "e" * 64, extract_label(PDF, LABEL_A))


def test_invalidation_drops_every_entry_and_the_next_read_rebuilds_the_right_one(env) -> None:
    review = two_labels(env)
    review.extraction(LABEL_A)
    review.extraction(LABEL_B)
    review._ex_cache.clear()  # what a Guide verification does
    assert review.extraction(LABEL_B).label_file_id == LABEL_B and review.extraction(LABEL_A).label_file_id == LABEL_A
    review.invalidate_extractions(LABEL_A)
    assert (LABEL_A, SHA) not in review._ex_cache and (LABEL_B, SHA) in review._ex_cache  # only the named label is dropped


# ------------------------------------------------------------------ reproducibility and preservation of source text
def test_extraction_is_reproducible_and_preserves_the_original_text_and_provenance(env) -> None:
    review = two_labels(env)
    cached = review.extraction(LABEL_A)
    fresh = extract_label(PDF, LABEL_A)
    assert [(i.item_id, i.page, i.text, i.lines) for i in cached.items] == [(i.item_id, i.page, i.text, i.lines) for i in fresh.items]
    assert cached.sha256 == fresh.sha256 == SHA and cached.n_pages == fresh.n_pages
    texts = {i.text for i in cached.items}
    assert TEXT in texts and "Wear gloves while mixing." in texts  # the source English is untouched


def test_the_package_is_reproducible_across_independent_services_whatever_the_ingest_order(env, tmp_path) -> None:
    """Service 1 ingests A then B; the packages of A built there and in a fresh service that ingests only A are identical."""
    app, settings, _, u = env
    two_labels(env)
    first = u["pub"].post(f"/api/labels/{LABEL_A}/package").json()["contentHash"]
    from test_service_security import Api, make_user

    from ev_service.app import create_app
    from ev_service.config import Settings

    other = create_app(Settings(data_dir=tmp_path / "other", guide_dir=settings.guide_dir, clock=settings.clock, secure_cookies=False, argon2_time_cost=1,
                                argon2_memory_kib=8 * 1024, max_upload_bytes=300_000))
    make_user(other, "adm", ["admin"])
    make_user(other, "pub", ["publisher"])
    adm, pub = Api(other), Api(other)
    assert adm.login("adm").status_code == 200 and pub.login("pub").status_code == 200
    assert ingest(adm, PDF, LABEL_A).status_code == 201
    assert pub.post(f"/api/labels/{LABEL_A}/package").json()["contentHash"] == first


def test_the_default_label_helper_still_works_end_to_end(env) -> None:
    """Sanity: the ordinary single-label flow is unaffected by the identity check."""
    app, _, _, u = env
    assert ingest(u["adm"]).status_code == 201
    rid = request_for(app, u, TEXT)
    assert u["trans"].post("/api/submissions", {"requestId": rid, "esText": ES12}).status_code == 201
    qualify(app, u, "appr", "reviewer")
    assert app.state.review.extraction(LABEL).label_file_id == LABEL


def test_a_two_column_bilingual_pdf_also_satisfies_the_identity_rule(env) -> None:
    """The item-id prefix rule must hold for every item kind the extractor produces, not only a one-column page (real corpus labels were checked separately)."""
    from pdfgen import make_two_column_pdf
    from test_service_workflow import EN_COL, ES_COL

    app, _, _, u = env
    bilingual = make_two_column_pdf("PRECAUTIONARY STATEMENTS", EN_COL, ES_COL)
    assert ingest(u["adm"], bilingual, "SYN-BI-1", acceptedDate="2025-01-01").status_code == 201
    ex = app.state.review.extraction("SYN-BI-1")
    assert ex.label_file_id == "SYN-BI-1" and ex.items and all(i.item_id.startswith("SYN-BI-1:") for i in ex.items)
