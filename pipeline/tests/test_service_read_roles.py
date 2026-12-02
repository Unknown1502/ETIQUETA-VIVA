"""D-08: every read route of the review service is gated by role (docs/12-api-contracts.md §6). SYNTHETIC data only.

The expected access below is written out literally and independently of `READ_ROLES`: it is the documented role table, not a copy of
the implementation. `admin` is an operator account with NO implicit reviewer authority (D-07): it reads only what administration needs.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
from typing import Any

import pytest
from test_service_security import Api, make_user
from test_service_workflow import ES12, LABEL, ingest, qualify, request_for
from test_service_workflow import env as workflow_env  # noqa: F401  (a pytest fixture, found by name and wrapped below)


@pytest.fixture(name="env")
def _env(request: pytest.FixtureRequest) -> Any:
    return request.getfixturevalue("workflow_env")


ROLE_USERS = {"admin": "adm", "translator": "trans", "approver": "appr", "adjudicator": "adj", "guide_reviewer": "gr", "publisher": "pub", "auditor": "aud"}

# endpoint -> roles allowed; `admin` appears only where an operator needs the data to administer (labels, statements, dashboard, users)
TABLE: dict[str, set[str]] = {
    "/api/labels": {"admin", "translator", "approver", "adjudicator", "publisher", "auditor"},
    f"/api/labels/{LABEL}/statements": {"admin", "translator", "approver", "adjudicator", "publisher", "auditor"},
    f"/api/labels/{LABEL}/official-pairs": {"approver", "adjudicator", "auditor"},
    f"/api/labels/{LABEL}/pages/1.png": {"translator", "approver", "adjudicator", "auditor"},
    "/api/submissions": {"translator", "approver", "adjudicator", "auditor"},
    "/api/guide/entries": {"guide_reviewer", "auditor"},
    "/api/packages": {"publisher", "auditor"},
    "/api/dashboard": {"admin", "approver", "adjudicator", "publisher", "guide_reviewer", "auditor"},
    f"/api/export/labels/{LABEL}/statements.json": {"approver", "adjudicator", "publisher", "auditor"},
    # already gated before D-08; kept in the matrix so a regression shows up here
    "/api/users": {"admin"},
    "/api/audit": {"auditor"},
    "/api/export/audit.csv": {"auditor"},
}


@pytest.mark.parametrize("url", sorted(TABLE))
def test_read_route_matrix_for_every_role_and_an_anonymous_client(env, url: str) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    assert Api(app).get(url).status_code == 401, f"anonymous GET {url}"
    for role, user in ROLE_USERS.items():
        code = u[user].get(url).status_code
        if role in TABLE[url]:
            assert code not in (401, 403), f"{role} must be allowed on {url}, got {code}"
        else:
            assert code == 403, f"{role} must be refused on {url}, got {code}"


def test_a_label_with_a_restricted_bilingual_source_packet_has_reviewer_only_page_images(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    assert u["trans"].get(f"/api/labels/{LABEL}/pages/1.png").status_code == 200
    app.state.con.execute(
        "INSERT INTO source_documents(document_id,product_id,label_file_id,kind,document_date,page_start,page_end,source_url,sha256,bytes,provenance_note,imported_at) "
        "VALUES ('SYN-DOC','1-1',?,'BILINGUAL_SUPPLEMENTAL_MATERIAL','2018-08-31',1,1,'synthetic://x',?,1,'synthetic','2026-01-01')", (LABEL, "0" * 64))
    assert u["trans"].get(f"/api/labels/{LABEL}/pages/1.png").status_code == 403
    assert u["pub"].get(f"/api/labels/{LABEL}/pages/1.png").status_code == 403
    assert u["appr"].get(f"/api/labels/{LABEL}/pages/1.png").status_code == 200
    assert u["aud"].get(f"/api/labels/{LABEL}/pages/1.png").status_code == 200


def _submit(app: Any, u: dict[str, Api]) -> str:
    request_id = request_for(app, u, "Do not enter the treated area for 12 hours.")
    return str(u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"])


def test_submissions_are_visible_only_to_the_side_that_owns_them(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    sub_id = _submit(app, u)  # author: trans, assigned reviewer: appr
    make_user(app, "trans2", ["translator"])
    other = Api(app)
    assert other.login("trans2").status_code == 200

    def ids(who: Api) -> list[str]:
        r = who.get("/api/submissions")
        assert r.status_code == 200, r.text
        return [s["submissionId"] for s in r.json()]

    assert ids(u["trans"]) == [sub_id]  # the author
    assert ids(u["appr"]) == [sub_id]  # the assigned independent reviewer
    assert ids(u["aud"]) == [sub_id]
    assert u["adm"].get("/api/submissions").status_code == 403  # an operator is not a reviewer (D-07)
    assert ids(other) == []  # another translator
    assert ids(u["appr2"]) == []  # an approver the request was not assigned to
    assert ids(u["both"]) == []  # a translator+approver who is neither the author nor the assigned reviewer
    assert ids(u["adj"]) == []  # nothing to adjudicate yet


def test_a_translator_does_not_see_the_reviewers_alternative_text_before_adjudication(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    sub_id = _submit(app, u)
    alt = "SYNTHETIC ALT no 12 horas"  # ev-allow-spanish: synthetic workflow marker
    assert u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "disagree", "reviewerText": alt, "note": "Synthetic disagreement."}).status_code == 200
    mine = u["trans"].get("/api/submissions").json()
    assert [s["submissionId"] for s in mine] == [sub_id] and mine[0]["state"] == "DISAGREEMENT"
    assert alt not in json.dumps(mine) and "reviewerText" not in json.dumps(mine)
    assert alt in json.dumps(u["appr"].get("/api/submissions").json())  # the reviewer and the adjudicator need it
    assert [s["submissionId"] for s in u["adj"].get("/api/submissions").json()] == [sub_id]
    qid = qualify(app, u, "adj", "adjudicator")
    assert u["adj"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid, "note": "Compared both records."}).status_code == 200
    assert alt in json.dumps(u["trans"].get("/api/submissions").json())  # once decided, the record is no longer blind


# ------------------------------------------------------------------ D-21: robustness of two review-service routes
def test_import_accepted_with_a_missing_or_unreadable_file_is_a_clear_4xx_not_a_500(env, tmp_path) -> None:
    _, s, _, u = env
    s.accepted_candidates_path = tmp_path / "no-such-file.json"
    r = u["adm"].post("/api/source-candidates/import-accepted")
    assert r.status_code == 404 and "not available" in r.json()["error"]
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    s.accepted_candidates_path = broken
    r2 = u["adm"].post("/api/source-candidates/import-accepted")
    assert r2.status_code == 422 and "not readable" in r2.json()["error"]


@pytest.mark.parametrize("bbox", ["nan,0,1,1", "0,0,inf,1", "-inf,0,1,1", "1,2,3", "a,b,c,d"])
def test_a_page_image_refuses_a_non_finite_or_malformed_bbox(env, bbox: str) -> None:
    _, _, _, u = env
    ingest(u["adm"])
    assert u["appr"].get(f"/api/labels/{LABEL}/pages/1.png?bbox={bbox}").status_code == 422
    assert u["appr"].get(f"/api/labels/{LABEL}/pages/1.png?bbox=1,2,30,40").status_code == 200
