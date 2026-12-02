"""D-07: no implicit administrator authority, explicit role separation, no self-issued qualifications. SYNTHETIC users and data only.

`admin` runs the service (users, labels, qualifications, assignments, imports). It is not a reviewer: it never inherits the
translator, approver, adjudicator, guide-reviewer, publisher or auditor authority, and it cannot qualify itself. Whether a second
human exists to issue a qualification is an owner-governance matter that no test can establish.

The expectations below are written out independently of the implementation (the documented table in docs/12 §6, marked proposed).
"""
# ruff: noqa: E501

from __future__ import annotations

import json
from typing import Any

import pytest
from test_service_security import Api, make_user
from test_service_workflow import ES12, LABEL, ingest, qualify, request_for
from test_service_workflow import env as workflow_env  # noqa: F401  (a pytest fixture, found by name and wrapped below)

ZERO = "0" * 64
ROLE_USERS = {"admin": "adm", "translator": "trans", "approver": "appr", "adjudicator": "adj", "guide_reviewer": "gr", "publisher": "pub", "auditor": "aud"}


@pytest.fixture(name="env")
def _env(request: pytest.FixtureRequest) -> Any:
    return request.getfixturevalue("workflow_env")


# (method, url, json body, roles that pass the ROLE gate). The allowed roles may still be refused later for a different reason (a missing
# qualification, no such record); only the role refusal itself is asserted.
ACTIONS: list[tuple[str, str, dict[str, Any] | None, set[str]]] = [
    ("POST", "/api/users", {"username": "zz", "password": "correct-horse-battery", "roles": ["translator"]}, {"admin"}),
    ("PATCH", "/api/users/999", {"active": True}, {"admin"}),
    ("POST", "/api/epa/ingest", {"queryRegNo": "1-1", "productId": "1-1", "labelFileId": "000001-00001-20260101"}, {"admin"}),
    ("POST", "/api/qualifications", {"userId": 999, "kind": "reviewer", "credentialReference": "SYNTHETIC-REF"}, {"admin"}),
    ("POST", "/api/translation-requests", {"labelFileId": LABEL, "statementId": "x", "translator": "a", "reviewer": "b"}, {"admin"}),
    ("POST", "/api/submissions", {"requestId": "req-none", "esText": ES12}, {"translator"}),
    ("POST", "/api/submissions/sub-none/decision", {"decision": "approve"}, {"approver"}),
    ("POST", "/api/submissions/sub-none/adjudicate", {"selection": "REJECT", "qualificationId": "qual-none", "note": "n"}, {"adjudicator"}),
    ("POST", f"/api/labels/{LABEL}/official-pairs/p/confirm", {}, {"approver"}),
    ("POST", "/api/guide/verify", {"entryId": "G1", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": ZERO, "seenEsSha256": ZERO}, {"guide_reviewer"}),
    ("POST", "/api/source-candidates/import-accepted", None, {"admin"}),
    ("GET", f"/api/source-candidates/{LABEL}", None, {"approver", "adjudicator", "auditor"}),
    ("POST", "/api/source-candidates/pair-none/review", {"decision": "APPROVE", "qualificationId": "qual-none", "note": "n"}, {"approver"}),
    ("POST", "/api/source-candidates/pair-none/adjudicate", {"decision": "APPROVE", "qualificationId": "qual-none", "note": "n"}, {"adjudicator"}),
    ("POST", f"/api/labels/{LABEL}/package", None, {"publisher"}),
    ("POST", "/api/packages/" + ZERO + "/publish", None, {"publisher"}),
    ("GET", "/api/audit", None, {"auditor"}),
    ("GET", "/api/export/audit.csv", None, {"auditor"}),
]


def _call(who: Api, method: str, url: str, body: dict[str, Any] | None) -> Any:
    if method == "GET":
        return who.get(url)
    if method == "PATCH":
        return who.patch(url, body)
    return who.post(url, body)


def _role_refusal(response: Any) -> bool:
    return bool(response.status_code == 403 and "requires one of the roles" in response.json().get("error", ""))


@pytest.mark.parametrize("method,url,body,allowed", ACTIONS, ids=[f"{m} {u}" for m, u, _, _ in ACTIONS])
def test_role_by_action_matrix_with_no_implicit_admin_pass(env, method: str, url: str, body: dict[str, Any] | None, allowed: set[str]) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    assert _call(Api(app), method, url, body).status_code == 401, "anonymous"
    for role, user in ROLE_USERS.items():
        if method == "POST" and url == "/api/epa/ingest":
            if role != "admin":  # the admin path would open a network connection; the refusal is what matters here
                assert _role_refusal(_call(u[user], method, url, body)), f"{role} must be refused on {method} {url}"
            continue
        refused = _role_refusal(_call(u[user], method, url, body))
        assert refused is (role not in allowed), f"{role} on {method} {url}: role refusal={refused}, allowed={role in allowed}"


def test_an_administrator_cannot_approve_adjudicate_verify_publish_or_audit(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    assert _role_refusal(u["adm"].post("/api/submissions/x/decision", {"decision": "approve"}))
    assert _role_refusal(u["adm"].post("/api/submissions/x/adjudicate", {"selection": "REJECT", "qualificationId": "qual-x", "note": "n"}))
    assert _role_refusal(u["adm"].post("/api/guide/verify", {"entryId": "G1", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": ZERO, "seenEsSha256": ZERO}))
    assert _role_refusal(u["adm"].post(f"/api/labels/{LABEL}/package"))
    assert _role_refusal(u["adm"].get("/api/audit"))
    assert _role_refusal(u["adm"].get(f"/api/labels/{LABEL}/official-pairs"))
    assert _role_refusal(u["adm"].get("/api/submissions"))
    # and the only reads it keeps are the ones administration needs
    assert u["adm"].get("/api/labels").status_code == 200
    assert u["adm"].get(f"/api/labels/{LABEL}/statements").status_code == 200
    assert u["adm"].get("/api/dashboard").status_code == 200


# ------------------------------------------------------------------ self-qualification
def _make_logged_in(app: Any, name: str, roles: list[str]) -> Api:
    make_user(app, name, roles)
    api = Api(app)
    assert api.login(name).status_code == 200
    return api


def _user_id(app: Any, name: str) -> int:
    return int(app.state.con.execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()["id"])


def test_a_qualification_cannot_be_recorded_for_yourself_and_the_refusal_is_audited(env) -> None:
    app, _, _, u = env
    r = u["adm"].post("/api/qualifications", {"userId": _user_id(app, "adm"), "kind": "reviewer", "credentialReference": "SYNTHETIC-SELF-ISSUED"})
    assert r.status_code == 403 and "yourself" in r.json()["error"]
    assert app.state.con.execute("SELECT COUNT(*) FROM qualifications WHERE user_id=?", (_user_id(app, "adm"),)).fetchone()[0] == 0
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='QUALIFICATION_REFUSED'").fetchone()[0] == 1
    # a different administrator can record one for somebody else: the rule is about who issues, not about the person holding it
    _make_logged_in(app, "adm2", ["admin"])
    other = Api(app)
    assert other.login("adm2").status_code == 200
    assert other.post("/api/qualifications", {"userId": _user_id(app, "appr"), "kind": "reviewer", "credentialReference": "SYNTHETIC-OTHER-ISSUED"}).status_code == 201


def test_a_self_issued_qualification_already_in_the_database_is_never_honoured(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    _make_logged_in(app, "legacy", ["approver"])
    app.state.con.execute("INSERT INTO qualifications(qualification_id,user_id,kind,credential_reference,verified_by,verified_at) VALUES ('qual-legacy',?,'reviewer','SYNTHETIC',?,'2026-01-01T00:00:00+00:00')",
                          (_user_id(app, "legacy"), "legacy"))
    qualify(app, u, "trans", "translator")
    statement = next(s["id"] for s in u["adm"].get(f"/api/labels/{LABEL}/statements").json()["statements"] if s["en"] == "Do not enter the treated area for 12 hours.")
    r = u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "trans", "reviewer": "legacy"})
    assert r.status_code == 409 and "qualifications" in r.json()["error"]  # the record does not count as a qualification
    assert app.state.con.execute("SELECT COUNT(*) FROM translation_requests").fetchone()[0] == 0


def test_an_administrator_cannot_change_their_own_roles_and_the_admin_role_never_combines_with_review_roles(env) -> None:
    app, _, _, u = env
    me = _user_id(app, "adm")
    r = u["adm"].patch(f"/api/users/{me}", {"roles": ["admin", "approver", "adjudicator", "auditor"]})
    assert r.status_code == 403 and "your own roles" in r.json()["error"]
    assert u["adm"].patch(f"/api/users/{me}", {"roles": ["admin"]}).status_code == 200  # no change is not an escalation
    _make_logged_in(app, "adm2", ["admin"])
    other = Api(app)
    assert other.login("adm2").status_code == 200
    # one administrator cannot hand another administrator (or itself through a peer) review authority: the combination is refused outright
    for roles in (["admin", "approver"], ["admin", "adjudicator"], ["admin", "auditor"], ["admin", "publisher"], ["admin", "guide_reviewer"], ["admin", "translator"]):
        refused = other.patch(f"/api/users/{me}", {"roles": roles})
        assert refused.status_code == 422 and "cannot be combined" in refused.json()["error"], roles
    # and a reviewer cannot be made an administrator while keeping review authority
    assert other.patch(f"/api/users/{_user_id(app, 'appr')}", {"roles": ["approver", "admin"]}).status_code == 422
    assert other.patch(f"/api/users/{_user_id(app, 'appr')}", {"roles": ["admin"]}).status_code == 200  # a plain role change by another administrator is allowed
    assert app.state.con.execute("SELECT roles FROM users WHERE username='adm'").fetchone()["roles"] == '["admin"]'


@pytest.mark.parametrize("roles", [["admin", "approver"], ["admin", "adjudicator", "auditor"], ["translator", "admin"]])
def test_creating_an_account_that_combines_admin_with_a_review_role_is_refused(env, roles: list[str]) -> None:
    _, _, _, u = env
    r = u["adm"].post("/api/users", {"username": "combo", "password": "correct-horse-battery", "roles": roles})
    assert r.status_code == 422 and "cannot be combined" in r.json()["error"]
    assert not any(x["username"] == "combo" for x in u["adm"].get("/api/users").json())


def test_an_account_stored_with_admin_and_review_roles_fails_closed_to_administrative_authority_only(env) -> None:
    """Older or hand-edited data: the combination is never honoured at request time, so the review roles do nothing."""
    app, _, _, u = env
    ingest(u["adm"])
    make_user(app, "legacyboth", ["translator"])
    app.state.con.execute("UPDATE users SET roles=? WHERE username='legacyboth'", ('["admin", "approver", "translator"]',))
    api = Api(app)
    login = api.login("legacyboth")
    assert login.status_code == 200 and login.json()["roles"] == ["admin"]
    assert _role_refusal(api.post("/api/submissions/x/decision", {"decision": "approve"}))
    assert _role_refusal(api.post("/api/submissions", {"requestId": "req-none", "esText": ES12}))
    assert api.get("/api/users").status_code == 200  # still an administrator


def test_the_person_who_assigns_cannot_be_the_translator_or_the_reviewer(env) -> None:
    """Defence in depth: the role rule already stops an administrator from holding review roles, so the case is built from stored data."""
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    statement = next(s["id"] for s in u["adm"].get(f"/api/labels/{LABEL}/statements").json()["statements"] if s["en"] == text)
    qualify(app, u, "trans", "translator")
    qualify(app, u, "appr", "reviewer")
    assert u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "adm", "reviewer": "appr"}).status_code == 409
    assert u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "trans", "reviewer": "adm"}).status_code == 409
    assert app.state.con.execute("SELECT COUNT(*) FROM translation_requests").fetchone()[0] == 0
    assert u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "trans", "reviewer": "appr"}).status_code == 201


def test_a_reviewer_without_a_recorded_qualification_cannot_decide_and_the_refusal_is_audited(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    request_id = request_for(app, u, "Do not enter the treated area for 12 hours.")
    sub_id = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    app.state.con.execute("UPDATE qualifications SET active=0 WHERE kind='reviewer'")  # the qualification lapsed after the assignment
    r = u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"})
    assert r.status_code == 403 and "qualification" in r.json()["error"]
    assert u["adm"].get(f"/api/labels/{LABEL}/statements").status_code == 200
    assert app.state.con.execute("SELECT state FROM submissions WHERE submission_id=?", (sub_id,)).fetchone()["state"] == "SUBMITTED"
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='TRANSLATION_APPROVE_REFUSED'").fetchone()[0] == 1


def test_two_decisions_need_two_different_qualified_people(env) -> None:
    """Translator, reviewer and adjudicator are three people. Neither the author nor an unassigned qualified reviewer can stand in."""
    app, _, _, u = env
    ingest(u["adm"])
    request_id = request_for(app, u, "Do not enter the treated area for 12 hours.")  # author trans, reviewer appr
    sub_id = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    qualify(app, u, "appr2", "reviewer")  # qualified, but not the assigned reviewer
    assert u["appr2"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"}).status_code == 403
    assert u["trans"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"}).status_code == 403  # the author has no approver role at all
    alt = "SYNTHETIC ALT no 12 horas"  # ev-allow-spanish: synthetic workflow marker
    assert u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "disagree", "reviewerText": alt, "note": "Synthetic disagreement."}).status_code == 200
    qid = qualify(app, u, "adj", "adjudicator")
    assert u["adm"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid, "note": "n"}).status_code == 403  # admin is not an adjudicator
    assert u["appr"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid, "note": "n"}).status_code == 403
    assert u["adj"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid, "note": "Compared both records."}).status_code == 200


def test_cross_reviewer_submission_isolation(env) -> None:
    """Each reviewer sees only the submissions assigned to them; another qualified reviewer sees none of them."""
    app, _, _, u = env
    ingest(u["adm"])
    _submit_id = u["trans"].post("/api/submissions", {"requestId": request_for(app, u, "Do not enter the treated area for 12 hours."), "esText": ES12}).json()["submissionId"]
    qualify(app, u, "appr2", "reviewer")
    assert [s["submissionId"] for s in u["appr"].get("/api/submissions").json()] == [_submit_id]
    assert u["appr2"].get("/api/submissions").json() == []
    assert u["adm"].get("/api/submissions").status_code == 403


def test_guide_verification_and_packaging_need_their_own_roles_not_an_administrator(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    assert _role_refusal(u["adm"].post(f"/api/labels/{LABEL}/package"))
    assert _role_refusal(u["adm"].post("/api/packages/" + ZERO + "/publish"))
    assert not _role_refusal(u["pub"].post(f"/api/labels/{LABEL}/package"))
    assert not _role_refusal(u["gr"].post("/api/guide/verify", {"entryId": "NOPE", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": ZERO, "seenEsSha256": ZERO}))


# ------------------------------------------------------------------ findings of the independent audit (aud_s7Ozn0LVOo): multi-role accounts and qualification lifecycle
def _disagreement(app: Any, u: dict[str, Api], author: str) -> tuple[str, str]:
    """An author holding extra roles; the assigned reviewer records a disagreement with an alternative text. Returns (submission id, alternative)."""
    ingest(u["adm"])
    request_id = request_for(app, u, "Do not enter the treated area for 12 hours.", translator=author)
    sub_id = str(u[author].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"])
    alt = "SYNTHETIC ALT no 12 horas"  # ev-allow-spanish: synthetic workflow marker
    assert u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "disagree", "reviewerText": alt, "note": "Synthetic disagreement."}).status_code == 200
    return sub_id, alt


@pytest.mark.parametrize("extra_role", ["adjudicator", "auditor", "approver"])
def test_blind_review_holds_for_an_author_who_also_holds_another_role(env, extra_role: str) -> None:
    app, _, _, u = env
    make_user(app, "multi", ["translator", extra_role])
    api = Api(app)
    assert api.login("multi").status_code == 200
    u["multi"] = api
    sub_id, alt = _disagreement(app, u, "multi")
    mine = [s for s in api.get("/api/submissions").json() if s["submissionId"] == sub_id]
    assert len(mine) == 1
    assert alt not in json.dumps(mine) and "reviewerText" not in json.dumps(mine) and "reviewerEsSha256" not in json.dumps(mine)
    # the assigned reviewer, who is a different person, still sees it, and so does an unrelated auditor
    assert alt in json.dumps(u["appr"].get("/api/submissions").json())
    assert alt in json.dumps(u["aud"].get("/api/submissions").json())


def test_removing_and_regranting_a_role_does_not_revive_an_old_qualification(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    request_id = request_for(app, u, "Do not enter the treated area for 12 hours.")
    sub_id = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    uid = _user_id(app, "appr")
    assert u["adm"].patch(f"/api/users/{uid}", {"roles": ["translator"]}).status_code == 200  # approver removed: its qualification is retired and audited
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='QUALIFICATION_RETIRED'").fetchone()[0] == 1
    assert app.state.con.execute("SELECT active FROM qualifications WHERE user_id=? AND kind='reviewer'", (uid,)).fetchone()["active"] == 0
    assert u["adm"].patch(f"/api/users/{uid}", {"roles": ["approver"]}).status_code == 200  # re-granted: nothing comes back by itself
    back = Api(app)
    assert back.login("appr").status_code == 200
    refused = back.post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"})
    assert refused.status_code == 403 and "qualification" in refused.json()["error"]
    assert u["adm"].post("/api/qualifications", {"userId": uid, "kind": "reviewer", "credentialReference": "SYNTHETIC-RENEWED"}).status_code == 201  # a fresh, audited record
    assert back.post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"}).status_code == 200


def test_a_qualification_stops_counting_when_the_matching_role_is_missing_even_if_the_row_is_still_active(env) -> None:
    """Stored-data case (an edit made outside the API): the role is checked at use time, so an old active record cannot be relied on."""
    app, _, _, u = env
    ingest(u["adm"])
    qualify(app, u, "trans", "translator")
    qualify(app, u, "appr", "reviewer")
    app.state.con.execute("UPDATE users SET roles='[\"publisher\"]' WHERE username='trans'")  # the translator role is gone, the record is still active
    statement = next(s["id"] for s in u["adm"].get(f"/api/labels/{LABEL}/statements").json()["statements"] if s["en"] == "Do not enter the treated area for 12 hours.")
    refused = u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "trans", "reviewer": "appr"})
    assert refused.status_code == 409 and "qualifications" in refused.json()["error"]


def test_a_legacy_self_issued_qualification_is_caught_for_non_ascii_names_too(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    make_user(app, "ÁNA", ["approver"])
    app.state.con.execute("INSERT INTO qualifications(qualification_id,user_id,kind,credential_reference,verified_by,verified_at) VALUES ('qual-ana',?,'reviewer','SYNTHETIC','ána','2026-01-01T00:00:00+00:00')", (_user_id(app, "ÁNA"),))
    qualify(app, u, "trans", "translator")
    statement = next(s["id"] for s in u["adm"].get(f"/api/labels/{LABEL}/statements").json()["statements"] if s["en"] == "Do not enter the treated area for 12 hours.")
    r = u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": statement, "translator": "trans", "reviewer": "ÁNA"})
    assert r.status_code == 409 and "qualifications" in r.json()["error"]
