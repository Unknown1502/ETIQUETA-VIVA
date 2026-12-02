"""Authentication, sessions, CSRF, roles (SEC-AUTH, SEC-CSRF, SEC-RBAC). No default accounts; passwords are Argon2id; sessions are opaque
random tokens stored only as SHA-256 hashes; unsafe requests need a CSRF header equal to the session's token.

Roles (a user may hold several review/operating roles, but `admin` is never combined with them, D-07): admin, translator, approver,
adjudicator, guide_reviewer, publisher, auditor.
Separation of duties on translations is enforced in the workflow, not only here.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from ev_service import audit
from ev_service.config import Settings
from ev_service.db import tx

ROLES = frozenset({"admin", "translator", "approver", "adjudicator", "guide_reviewer", "publisher", "auditor"})
# D-07: the administrator account administers; it is never also a reviewer. Review authority must belong to a different account, so a
# single account cannot both grant/assign/qualify and review. (Whether two accounts are two different people is an owner matter.)
OPERATIONAL_ROLES = ROLES - {"admin"}
# The role a person must hold for a qualification of each kind to count. Removing the role retires the qualification (a re-grant needs a new one).
QUALIFICATION_ROLE = {"translator": "translator", "reviewer": "approver", "adjudicator": "adjudicator"}
MIN_PASSWORD = 12


def check_role_separation(roles: Iterable[str]) -> None:
    held = set(roles)
    if "admin" in held and held & OPERATIONAL_ROLES:
        raise AuthError(422, "the admin role cannot be combined with any review or operating role (translator, approver, adjudicator, guide_reviewer, publisher, auditor); use a separate account (D-07)")
USERNAME_RE_MAX = 64


class AuthError(Exception):
    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status, self.message = status, message


@dataclass(frozen=True)
class User:
    id: int
    username: str
    roles: frozenset[str]


@dataclass(frozen=True)
class Session:
    user: User
    csrf: str


def hasher(s: Settings) -> PasswordHasher:
    return PasswordHasher(time_cost=s.argon2_time_cost, memory_cost=s.argon2_memory_kib, parallelism=2)


def check_password_strength(pw: str, username: str) -> None:
    if len(pw) < MIN_PASSWORD:
        raise AuthError(422, f"password must be at least {MIN_PASSWORD} characters")
    if username.lower() in pw.lower():
        raise AuthError(422, "password must not contain the username")
    if len(set(pw)) < 5:
        raise AuthError(422, "password is too repetitive")


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts)


def create_user(con: sqlite3.Connection, s: Settings, username: str, password: str, roles: list[str], actor: str) -> User:
    username = username.strip()
    if not (1 <= len(username) <= USERNAME_RE_MAX) or not username.replace("-", "").replace("_", "").replace(".", "").isalnum():
        raise AuthError(422, "username must be 1-64 letters, digits, '-', '_' or '.'")
    bad = [r for r in roles if r not in ROLES]
    if bad or not roles:
        raise AuthError(422, f"roles must be a non-empty subset of {sorted(ROLES)}")
    check_role_separation(roles)
    check_password_strength(password, username)
    now = s.clock()
    try:
        with tx(con):
            cur = con.execute("INSERT INTO users(username, password_hash, roles, created_at) VALUES (?,?,?,?)",
                              (username, hasher(s).hash(password), json.dumps(sorted(set(roles))), now))
            audit.record(con, now, actor, "USER_CREATED", f"user:{username}", {"roles": sorted(set(roles))})
    except sqlite3.IntegrityError as exc:
        raise AuthError(409, "username already exists") from exc
    return User(int(cur.lastrowid or 0), username, frozenset(roles))


def _effective_roles(stored: Iterable[str]) -> frozenset[str]:
    held = frozenset(stored)
    if "admin" in held and held & OPERATIONAL_ROLES:
        return frozenset({"admin"})  # an account stored with both (older data) fails closed: administrative authority only, no review authority
    return held


def login(con: sqlite3.Connection, s: Settings, username: str, password: str) -> tuple[str, Session]:
    """Returns (raw session token, Session). Same error for unknown user and wrong password; lockout after repeated failures."""
    now = s.clock()
    row = con.execute("SELECT * FROM users WHERE username = ?", (username.strip(),)).fetchone()
    generic = AuthError(401, "invalid username or password")
    if row is None:
        _burn(s, password)
        raise generic
    if row["locked_until"] and _parse(row["locked_until"]) > _parse(now):
        with tx(con):
            audit.record(con, now, row["username"], "LOGIN_REFUSED_LOCKED", f"user:{row['username']}")
        raise AuthError(423, "account is temporarily locked after repeated failed logins")
    try:
        ok = row["active"] == 1 and hasher(s).verify(row["password_hash"], password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        ok = False
    if not ok:
        fails = row["failed_logins"] + 1
        lock = (_parse(now) + timedelta(seconds=s.lockout_s)).isoformat(timespec="seconds") if fails >= s.max_failed_logins else None
        with tx(con):
            con.execute("UPDATE users SET failed_logins = ?, locked_until = ? WHERE id = ?", (0 if lock else fails, lock, row["id"]))
            audit.record(con, now, row["username"], "LOGIN_FAILED", f"user:{row['username']}", {"locked": bool(lock)})
        raise generic
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    exp = (_parse(now) + timedelta(seconds=s.session_ttl_s)).isoformat(timespec="seconds")
    with tx(con):
        con.execute("UPDATE users SET failed_logins = 0, locked_until = NULL WHERE id = ?", (row["id"],))
        con.execute("INSERT INTO sessions(token_hash, user_id, csrf, created_at, expires_at) VALUES (?,?,?,?,?)",
                    (hashlib.sha256(token.encode()).hexdigest(), row["id"], csrf, now, exp))
        audit.record(con, now, row["username"], "LOGIN", f"user:{row['username']}")
    return token, Session(User(row["id"], row["username"], _effective_roles(json.loads(row["roles"]))), csrf)


def _burn(s: Settings, password: str) -> None:
    """Spend roughly the same time as a real verification so a missing user is not distinguishable by latency."""
    try:
        hasher(s).verify(_DUMMY.get(s.argon2_memory_kib) or _dummy(s), password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        pass


_DUMMY: dict[int, str] = {}


def _dummy(s: Settings) -> str:
    _DUMMY[s.argon2_memory_kib] = hasher(s).hash(secrets.token_urlsafe(16))
    return _DUMMY[s.argon2_memory_kib]


def session_from_token(con: sqlite3.Connection, s: Settings, token: str | None) -> Session | None:
    if not token:
        return None
    row = con.execute("SELECT s.csrf, s.expires_at, u.id, u.username, u.roles, u.active FROM sessions s JOIN users u ON u.id = s.user_id "
                      "WHERE s.token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
    if row is None or row["active"] != 1 or _parse(row["expires_at"]) <= _parse(s.clock()):
        return None
    return Session(User(row["id"], row["username"], _effective_roles(json.loads(row["roles"]))), row["csrf"])


def logout(con: sqlite3.Connection, s: Settings, token: str, sess: Session) -> None:
    with tx(con):
        con.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))
        audit.record(con, s.clock(), sess.user.username, "LOGOUT", f"user:{sess.user.username}")


def set_user_state(con: sqlite3.Connection, s: Settings, actor: str, user_id: int, *, active: bool | None = None, roles: list[str] | None = None) -> dict[str, Any]:
    row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if row is None:
        raise AuthError(404, "no such user")
    if roles is not None and (not roles or any(r not in ROLES for r in roles)):
        raise AuthError(422, f"roles must be a non-empty subset of {sorted(ROLES)}")
    new_active = row["active"] if active is None else int(active)
    new_roles = row["roles"] if roles is None else json.dumps(sorted(set(roles)))
    check_role_separation(json.loads(new_roles))
    with tx(con):
        con.execute("UPDATE users SET active = ?, roles = ? WHERE id = ?", (new_active, new_roles, user_id))
        lost = [kind for kind, role in QUALIFICATION_ROLE.items() if role in json.loads(row["roles"]) and role not in json.loads(new_roles)]
        for kind in lost:
            retired = con.execute("UPDATE qualifications SET active = 0 WHERE user_id = ? AND kind = ? AND active = 1", (user_id, kind)).rowcount
            if retired:
                audit.record(con, s.clock(), actor, "QUALIFICATION_RETIRED", f"user:{row['username']}", {"kind": kind, "reason": "the matching role was removed", "records": retired})
        if not new_active:
            con.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        audit.record(con, s.clock(), actor, "USER_UPDATED", f"user:{row['username']}", {"active": bool(new_active), "roles": json.loads(new_roles)})
    return {"id": user_id, "username": row["username"], "active": bool(new_active), "roles": json.loads(new_roles)}
