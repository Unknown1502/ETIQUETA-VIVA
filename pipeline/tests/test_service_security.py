"""Review service: authentication, sessions, CSRF, roles, lockout, headers, audit immutability (SEC-*). SYNTHETIC users only.

No default account exists: every user below is created by the test through the same code path the operator CLI uses.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from ev_service import audit, security
from ev_service.app import _csv_safe, create_app
from ev_service.config import Settings

PW = "correct-horse-battery"


class Clock:
    def __init__(self) -> None:
        self.t = datetime.fromisoformat("2026-01-01T00:00:00+00:00")

    def __call__(self) -> str:
        return self.t.isoformat(timespec="seconds")

    def advance(self, seconds: int) -> None:
        self.t += timedelta(seconds=seconds)


class Api:
    """A browser-like client: cookie jar plus the CSRF token returned by login."""

    def __init__(self, app: Any) -> None:
        self.c = TestClient(app, base_url="http://testserver", raise_server_exceptions=False)
        self.csrf = ""

    def login(self, username: str, password: str = PW) -> Any:
        r = self.c.post("/api/login", json={"username": username, "password": password})
        if r.status_code == 200:
            self.csrf = r.json()["csrf"]
        return r

    def get(self, url: str, **kw: Any) -> Any:
        return self.c.get(url, **kw)

    def post(self, url: str, json: Any = None, csrf: bool = True, **kw: Any) -> Any:
        h = {"X-CSRF-Token": self.csrf} if csrf else {}
        h.update(kw.pop("headers", {}))
        return self.c.post(url, json=json, headers=h, **kw)

    def patch(self, url: str, json: Any = None) -> Any:
        return self.c.patch(url, json=json, headers={"X-CSRF-Token": self.csrf})


@pytest.fixture
def env(tmp_path: Path):
    guide = tmp_path / "guide"
    guide.mkdir()
    (guide / "entries.json").write_text(json.dumps({"entries": []}), encoding="utf-8")
    clock = Clock()
    s = Settings(data_dir=tmp_path / "data", guide_dir=guide, clock=clock, secure_cookies=False, argon2_time_cost=1, argon2_memory_kib=8 * 1024,
                 max_upload_bytes=200_000)
    app = create_app(s)
    return app, s, clock


def make_user(app: Any, name: str, roles: list[str], password: str = PW) -> None:
    security.create_user(app.state.con, app.state.settings, name, password, roles, "test")


def as_user(app: Any, name: str, roles: list[str]) -> Api:
    make_user(app, name, roles)
    a = Api(app)
    assert a.login(name).status_code == 200
    return a


# ------------------------------------------------------------------ accounts
def test_a_fresh_installation_has_no_users_and_no_default_login(env) -> None:
    app, *_ = env
    assert app.state.con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"] == 0
    for u, p in (("admin", "admin"), ("admin", "password"), ("root", "root"), ("admin", "")):
        assert Api(app).login(u, p).status_code in (401, 422)


@pytest.mark.parametrize(("pw", "why"), [("short", "at least"), ("aaaaaaaaaaaaaaaa", "repetitive"), ("alice-alice-alice", "username")])
def test_weak_passwords_are_refused(env, pw: str, why: str) -> None:
    app, *_ = env
    with pytest.raises(security.AuthError, match=why):
        security.create_user(app.state.con, app.state.settings, "alice", pw, ["translator"], "t")


@pytest.mark.parametrize("name", ["", "has space", "semi;colon", "x" * 65, "quote'name", "<script>"])
def test_unsafe_usernames_are_refused(env, name: str) -> None:
    app, *_ = env
    with pytest.raises(security.AuthError):
        security.create_user(app.state.con, app.state.settings, name, PW, ["translator"], "t")


def test_unknown_roles_and_duplicate_usernames_are_refused(env) -> None:
    app, *_ = env
    with pytest.raises(security.AuthError, match="roles"):
        security.create_user(app.state.con, app.state.settings, "bob", PW, ["superuser"], "t")
    make_user(app, "bob", ["translator"])
    with pytest.raises(security.AuthError, match="exists"):
        security.create_user(app.state.con, app.state.settings, "BOB", PW, ["translator"], "t")


def test_passwords_are_stored_as_argon2_hashes_and_session_tokens_only_as_hashes(env) -> None:
    app, *_ = env
    a = as_user(app, "carol", ["translator"])
    row = app.state.con.execute("SELECT password_hash FROM users WHERE username='carol'").fetchone()
    assert row["password_hash"].startswith("$argon2id$") and PW not in row["password_hash"]
    token = a.c.cookies.get("ev_session")
    assert token and not any(token in str(dict(r)) for r in app.state.con.execute("SELECT * FROM sessions"))


# ------------------------------------------------------------------ login, lockout, sessions
def test_login_sets_an_httponly_samesite_strict_cookie_and_returns_a_csrf_token(env) -> None:
    app, *_ = env
    make_user(app, "dave", ["approver"])
    r = Api(app).login("dave")
    assert r.status_code == 200 and r.json()["roles"] == ["approver"] and len(r.json()["csrf"]) >= 20
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie


def test_secure_flag_is_set_by_default_in_production_settings(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path / "d", guide_dir=tmp_path, argon2_time_cost=1, argon2_memory_kib=8 * 1024)
    assert s.secure_cookies is True


def test_wrong_password_and_unknown_user_give_the_same_answer(env) -> None:
    app, *_ = env
    make_user(app, "erin", ["translator"])
    a, b = Api(app).login("erin", "wrong-password-x"), Api(app).login("nobody", "wrong-password-x")
    assert (a.status_code, a.json()) == (b.status_code, b.json()) == (401, {"error": "invalid username or password"})


def test_five_failures_lock_the_account_even_for_the_right_password_until_the_lockout_passes(env) -> None:
    app, s, clock = env
    make_user(app, "frank", ["translator"])
    for _ in range(s.max_failed_logins):
        assert Api(app).login("frank", "bad-password-123").status_code == 401
    assert Api(app).login("frank").status_code == 423
    clock.advance(s.lockout_s + 1)
    assert Api(app).login("frank").status_code == 200


def test_a_successful_login_resets_the_failure_counter(env) -> None:
    app, s, _ = env
    make_user(app, "gina", ["translator"])
    for _ in range(s.max_failed_logins - 1):
        Api(app).login("gina", "bad-password-123")
    assert Api(app).login("gina").status_code == 200
    for _ in range(s.max_failed_logins - 1):
        Api(app).login("gina", "bad-password-123")
    assert Api(app).login("gina").status_code == 200


def test_protected_endpoints_require_a_session(env) -> None:
    app, *_ = env
    c = Api(app)
    for url in ("/api/me", "/api/labels", "/api/dashboard", "/api/submissions", "/api/users", "/api/audit", "/api/packages", "/api/guide/entries"):
        assert c.get(url).status_code == 401, url


def test_a_session_expires(env) -> None:
    app, s, clock = env
    a = as_user(app, "hank", ["translator"])
    assert a.get("/api/me").status_code == 200
    clock.advance(s.session_ttl_s + 1)
    assert a.get("/api/me").status_code == 401


def test_logout_ends_the_session_server_side(env) -> None:
    app, *_ = env
    a = as_user(app, "iris", ["translator"])
    token = a.c.cookies.get("ev_session")
    assert a.post("/api/logout").status_code == 200
    a.c.cookies.set("ev_session", token)  # replay the old cookie
    assert a.get("/api/me").status_code == 401


def test_deactivating_a_user_kills_their_sessions(env) -> None:
    app, *_ = env
    admin = as_user(app, "root1", ["admin"])
    victim = as_user(app, "jack", ["translator"])
    uid = app.state.con.execute("SELECT id FROM users WHERE username='jack'").fetchone()["id"]
    assert admin.patch(f"/api/users/{uid}", {"active": False}).status_code == 200
    assert victim.get("/api/me").status_code == 401 and Api(app).login("jack").status_code == 401


def test_an_admin_cannot_lock_themselves_out(env) -> None:
    app, *_ = env
    admin = as_user(app, "root2", ["admin"])
    me = admin.get("/api/users").json()[0]["id"]
    assert admin.patch(f"/api/users/{me}", {"active": False}).status_code == 409
    assert admin.patch(f"/api/users/{me}", {"roles": ["translator"]}).status_code == 409


# ------------------------------------------------------------------ CSRF and origin
def test_unsafe_requests_need_the_csrf_header(env) -> None:
    app, *_ = env
    a = as_user(app, "kate", ["admin"])
    body = {"username": "newbie", "password": PW, "roles": ["translator"]}
    assert a.post("/api/users", body, csrf=False).status_code == 403
    assert a.post("/api/users", body, headers={"X-CSRF-Token": "wrong"}).status_code == 403
    assert a.post("/api/users", body).status_code == 201


def test_a_foreign_origin_is_refused_even_with_a_valid_session_and_token(env) -> None:
    app, *_ = env
    a = as_user(app, "liam", ["admin"])
    r = a.post("/api/users", {"username": "x1", "password": PW, "roles": ["translator"]}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    r2 = a.post("/api/users", {"username": "x2", "password": PW, "roles": ["translator"]}, headers={"Origin": "http://testserver"})
    assert r2.status_code == 201


# ------------------------------------------------------------------ roles
def test_roles_gate_every_privileged_endpoint(env) -> None:
    app, *_ = env
    tr = as_user(app, "tr", ["translator"])
    assert tr.get("/api/users").status_code == 403
    assert tr.post("/api/users", {"username": "z", "password": PW, "roles": ["admin"]}).status_code == 403
    assert tr.get("/api/audit").status_code == 403
    assert tr.get("/api/export/audit.csv").status_code == 403
    assert tr.post("/api/labels/x/package").status_code == 403
    assert tr.post("/api/packages/" + "a" * 64 + "/publish").status_code == 403
    assert tr.post("/api/guide/verify", {"entryId": "E1", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": "a" * 64, "seenEsSha256": "b" * 64}).status_code == 403
    assert tr.post("/api/labels?labelFileId=a&productId=b&productName=c", None).status_code == 403


def test_auditor_can_read_the_audit_log_but_cannot_change_anything(env) -> None:
    app, *_ = env
    au = as_user(app, "aud", ["auditor"])
    assert au.get("/api/audit").status_code == 200 and au.get("/api/export/audit.csv").status_code == 200
    assert au.post("/api/users", {"username": "q", "password": PW, "roles": ["admin"]}).status_code == 403


# ------------------------------------------------------------------ response hygiene
def test_security_headers_and_no_store_on_api_responses(env) -> None:
    app, *_ = env
    r = Api(app).get("/api/me")
    h = r.headers
    assert "default-src 'none'" in h["content-security-policy"] and "frame-ancestors 'none'" in h["content-security-policy"]
    assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY" and h["referrer-policy"] == "no-referrer"
    assert h["cache-control"] == "no-store"


def test_unexpected_errors_do_not_leak_internals(env) -> None:
    app, *_ = env
    a = as_user(app, "mia", ["admin"])
    app.state.review.list_labels = lambda: 1 / 0  # force a crash inside a route
    r = a.get("/api/labels")
    assert r.status_code == 500 and r.json() == {"error": "internal error"} and "Traceback" not in r.text and "division" not in r.text


def test_input_validation_rejects_oversized_and_malformed_bodies(env) -> None:
    app, *_ = env
    a = as_user(app, "ned", ["translator"])
    assert a.post("/api/submissions", {"labelFileId": "ok", "statementId": "s", "esText": "x" * 4001}).status_code == 422
    assert a.post("/api/submissions", {"labelFileId": "../../etc", "statementId": "s", "esText": "x"}).status_code == 422
    assert a.post("/api/submissions", {"labelFileId": "ok"}).status_code == 422
    assert a.get("/api/submissions?state=DROP TABLE").status_code == 422


def test_console_files_are_served_with_csp_and_only_by_allow_list(env) -> None:
    app, *_ = env
    c = Api(app)
    r = c.get("/console/")
    assert r.status_code == 200 and "script-src 'self'" in r.headers["content-security-policy"] and "<script src=\"/console/console.js\">" in r.text
    assert c.get("/console/console.js").status_code == 200 and c.get("/console/console.css").status_code == 200
    for bad in ("../app.py", "..%2Fapp.py", "index.html.bak", "console.js%00"):
        assert c.get("/console/" + bad).status_code in (404, 400), bad


def test_console_script_never_uses_innerhtml_or_eval() -> None:
    js = (Path(__file__).resolve().parents[1] / "ev_service" / "console" / "console.js").read_text(encoding="utf-8")
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert banned not in js, banned


# ------------------------------------------------------------------ audit log
def test_every_account_action_is_audited_and_the_chain_verifies(env) -> None:
    app, *_ = env
    a = as_user(app, "olga", ["admin"])
    a.post("/api/users", {"username": "pat", "password": PW, "roles": ["translator"]})
    Api(app).login("pat", "bad-password-123")
    acts = [r["action"] for r in audit.rows(app.state.con)]
    assert {"USER_CREATED", "LOGIN", "LOGIN_FAILED"} <= set(acts)
    assert audit.verify(app.state.con) == []


def test_the_database_itself_refuses_to_update_or_delete_audit_rows(env) -> None:
    app, *_ = env
    as_user(app, "quin", ["admin"])
    con = app.state.con
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        con.execute("UPDATE audit_log SET actor = 'someone-else' WHERE seq = 1")
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        con.execute("DELETE FROM audit_log WHERE seq = 1")


def test_tampering_with_the_audit_log_outside_the_application_is_detected(env) -> None:
    app, s, _ = env
    as_user(app, "ruth", ["admin"])
    make_user(app, "sam", ["translator"])
    con = app.state.con
    con.execute("DROP TRIGGER audit_no_update")  # an attacker with file access removes the guard...
    con.execute("UPDATE audit_log SET actor = 'framed' WHERE seq = 2")
    problems = audit.verify(con)
    assert problems and "edited" in problems[0]
    con.execute("DROP TRIGGER audit_no_delete")
    con.execute("DELETE FROM audit_log WHERE seq = 1")
    assert any("removed" in p or "prev_hash" in p for p in audit.verify(con))


def test_csv_export_neutralises_spreadsheet_formulas() -> None:
    out = _csv_safe('a,b\n=HYPERLINK("x"),+1\n-2,@x\nplain,ok\n')
    assert "'=HYPERLINK" in out and "'+1" in out and "'-2" in out and "'@x" in out and "plain,ok" in out
