"""N3 (authorization re-audit): the qualification lifecycle never produces an unhandled 500. SYNTHETIC users only.

Rules under test (no renewal policy is invented; reissuing a retired reference is an OWNER decision, DEC-033):
- a retired or revoked record is kept as history and is never reactivated;
- the same credential reference is never recorded twice for one person and kind (409 with a defined message);
- a second ACTIVE qualification of the same person and kind is not recorded (409);
- a different reference after retirement is still accepted (existing behaviour), as a new record next to the retired one;
- issuer and holder must differ (403); any uniqueness conflict that slips past the checks is a 409.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
from typing import Any

import pytest
from test_service_workflow import env as workflow_env  # noqa: F401  (a pytest fixture, found by name and wrapped below)

from ev_pipeline.util import sha256_bytes


@pytest.fixture(name="env")
def _env(request: pytest.FixtureRequest) -> Any:
    return request.getfixturevalue("workflow_env")


def _uid(app: Any, name: str) -> int:
    return int(app.state.con.execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()["id"])


def _issue(users: dict[str, Any], app: Any, holder: str, kind: str, ref: str, issuer: str = "adm") -> Any:
    return users[issuer].post("/api/qualifications", {"userId": _uid(app, holder), "kind": kind, "credentialReference": ref})


def _rows(app: Any, holder: str, kind: str) -> list[tuple[str, int, str | None]]:
    return [(r["credential_reference"], r["active"], r["revoked_by"]) for r in app.state.con.execute(
        "SELECT credential_reference, active, revoked_by FROM qualifications WHERE user_id=? AND kind=? ORDER BY rowid", (_uid(app, holder), kind))]


def _retire_by_role_removal(users: dict[str, Any], app: Any, holder: str, keep: list[str], regrant: list[str]) -> None:
    uid = _uid(app, holder)
    assert users["adm"].patch(f"/api/users/{uid}", {"roles": keep}).status_code == 200  # the matching role goes: the qualification is retired
    assert users["adm"].patch(f"/api/users/{uid}", {"roles": regrant}).status_code == 200


def test_the_same_reference_after_retirement_is_a_defined_409_history_is_kept_and_nothing_is_reactivated(env) -> None:
    app, _, _, u = env
    assert _issue(u, app, "appr2", "reviewer", "SAME-REF").status_code == 201
    _retire_by_role_removal(u, app, "appr2", ["translator"], ["approver"])
    before = _rows(app, "appr2", "reviewer")
    assert before == [("SAME-REF", 0, None)]
    refused = _issue(u, app, "appr2", "reviewer", "SAME-REF")
    assert refused.status_code == 409
    message = refused.json()["error"]
    assert "retired" in message and "not reactivated" in message and "DEC-033" in message
    assert "SAME-REF" not in message and "appr2" not in message and "internal" not in message.lower()  # useful, and nothing sensitive echoed
    assert _rows(app, "appr2", "reviewer") == before  # the retired record is still there, still inactive, and no row was added
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='QUALIFICATION_REFUSED'").fetchone()[0] == 1


def test_a_retired_record_never_authorizes_even_after_the_role_is_regranted(env) -> None:
    app, _, _, u = env
    assert _issue(u, app, "appr2", "reviewer", "OLD-REF").status_code == 201
    _retire_by_role_removal(u, app, "appr2", ["translator"], ["approver"])
    assert _issue(u, app, "appr2", "reviewer", "OLD-REF").status_code == 409
    assert app.state.con.execute("SELECT active FROM qualifications WHERE credential_reference='OLD-REF'").fetchone()["active"] == 0


def test_a_different_reference_after_retirement_is_recorded_as_a_new_record_next_to_the_retired_one(env) -> None:
    app, _, _, u = env
    assert _issue(u, app, "appr2", "reviewer", "REF-ONE").status_code == 201
    _retire_by_role_removal(u, app, "appr2", ["translator"], ["approver"])
    again = _issue(u, app, "appr2", "reviewer", "REF-TWO")
    assert again.status_code == 201
    assert _rows(app, "appr2", "reviewer") == [("REF-ONE", 0, None), ("REF-TWO", 1, None)]  # history preserved, exactly one active


def test_an_existing_active_qualification_blocks_a_duplicate_and_a_second_active_one(env) -> None:
    app, _, _, u = env
    assert _issue(u, app, "appr2", "reviewer", "ACTIVE-REF").status_code == 201
    same = _issue(u, app, "appr2", "reviewer", "ACTIVE-REF")
    other = _issue(u, app, "appr2", "reviewer", "ANOTHER-REF")
    assert same.status_code == 409 and "already has an active reviewer qualification with that credential reference" in same.json()["error"]
    assert other.status_code == 409 and "second active one is not recorded" in other.json()["error"]
    assert _rows(app, "appr2", "reviewer") == [("ACTIVE-REF", 1, None)]  # never two active records
    assert _issue(u, app, "adj", "adjudicator", "ACTIVE-REF").status_code == 201  # another kind and person are independent


def test_duplicate_issuance_in_a_row_is_201_then_409_never_500(env) -> None:
    app, _, _, u = env
    codes = [_issue(u, app, "appr2", "reviewer", "ONCE").status_code for _ in range(3)]
    assert codes == [201, 409, 409]


def test_a_revoked_record_is_history_too(env) -> None:
    app, _, _, u = env
    assert _issue(u, app, "appr2", "reviewer", "REVOKED-REF").status_code == 201
    app.state.con.execute("UPDATE qualifications SET active=0, revoked_by='someone', revoked_at='2026-01-02T00:00:00+00:00' WHERE credential_reference='REVOKED-REF'")  # no revoke route exists yet
    same = _issue(u, app, "appr2", "reviewer", "REVOKED-REF")
    assert same.status_code == 409 and "revoked" in same.json()["error"] and "not reactivated" in same.json()["error"]
    assert _rows(app, "appr2", "reviewer") == [("REVOKED-REF", 0, "someone")]
    # a revoked record authorizes nothing: the person cannot be assigned until a valid record exists
    text = "Do not enter the treated area for 12 hours."
    statement = next(s["id"] for s in u["adm"].get("/api/labels/SYN-000001-00001-20260101/statements").json()["statements"] if s["en"] == text) if _ingested(u) else None
    assert statement is not None
    assert _issue(u, app, "trans", "translator", "T-REF").status_code == 201
    refused = u["adm"].post("/api/translation-requests", {"labelFileId": "SYN-000001-00001-20260101", "statementId": statement, "translator": "trans", "reviewer": "appr2"})
    assert refused.status_code == 409


def _ingested(u: dict[str, Any]) -> bool:
    from test_service_workflow import ingest

    return bool(ingest(u["adm"]).status_code == 201)


def test_a_self_issued_qualification_is_still_refused_with_403(env) -> None:
    app, _, _, u = env
    refused = u["adm"].post("/api/qualifications", {"userId": _uid(app, "adm"), "kind": "reviewer", "credentialReference": "SELF"})
    assert refused.status_code == 403 and "yourself" in refused.json()["error"]
    assert _rows(app, "adm", "reviewer") == []


def test_a_database_uniqueness_conflict_that_slips_past_the_checks_is_a_409_not_a_500(env) -> None:
    """Force a primary-key collision (the qualification id is derived from person, kind, reference and the clock): the insert fails, the handler maps it."""
    app, _, clock, u = env
    appr2, ref = _uid(app, "appr2"), "COLLIDE"
    colliding_id = f"qual-{sha256_bytes(f'{appr2}|reviewer|{ref}|{clock()}'.encode())[:16]}"
    app.state.con.execute("INSERT INTO qualifications(qualification_id,user_id,kind,credential_reference,verified_by,verified_at) VALUES (?,?,?,?,?,?)",
                          (colliding_id, _uid(app, "trans"), "translator", "OTHER", "adm", clock()))
    response = _issue(u, app, "appr2", "reviewer", ref)
    assert response.status_code == 409 and "conflicts with an existing record" in response.json()["error"]
    assert _rows(app, "appr2", "reviewer") == []  # rolled back: no partial record, no audit row for a recorded qualification
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='QUALIFICATION_RECORDED' AND subject=?", (f"qualification:{colliding_id}",)).fetchone()[0] == 0


@pytest.mark.parametrize("kind,holder,role_ok", [("reviewer", "appr2", True), ("adjudicator", "adj", True), ("translator", "trans", True), ("reviewer", "trans", False)])
def test_no_lifecycle_case_returns_a_5xx(env, kind: str, holder: str, role_ok: bool) -> None:
    app, _, _, u = env
    results = [_issue(u, app, holder, kind, "R1").status_code, _issue(u, app, holder, kind, "R1").status_code, _issue(u, app, holder, kind, "R2").status_code]
    assert all(code < 500 for code in results), results
    assert (results[0] == 201) is role_ok
    assert json.dumps(results)  # for the failure message


def test_a_qualification_for_an_inactive_or_unknown_user_is_404_not_500(env) -> None:
    app, _, _, u = env
    assert u["adm"].post("/api/qualifications", {"userId": 987654, "kind": "reviewer", "credentialReference": "X"}).status_code == 404
