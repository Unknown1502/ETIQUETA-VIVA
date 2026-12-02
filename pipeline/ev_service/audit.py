"""Append-only, hash-chained audit log (SAFE-005, SEC-AUDIT). Every state change in the service writes exactly one row, inside the
same transaction as the change, so there is never a change without a record or a record without a change.

hash = SHA-256(prev_hash | ts | actor | action | subject | canonical(detail)). Verifying the chain detects an edited, removed or
reordered row even if someone bypassed the application (the database triggers also refuse UPDATE and DELETE).
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from ev_pipeline.util import canonical_json, sha256_text

GENESIS = "0" * 64


def _hash(prev: str, ts: str, actor: str, action: str, subject: str, detail: str) -> str:
    return sha256_text("|".join((prev, ts, actor, action, subject, detail)))


def record(con: sqlite3.Connection, ts: str, actor: str, action: str, subject: str, detail: dict[str, Any] | None = None) -> int:
    """Must be called inside the caller's write transaction."""
    row = con.execute("SELECT hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    prev = row["hash"] if row else GENESIS
    d = canonical_json(detail or {})
    cur = con.execute("INSERT INTO audit_log(ts, actor, action, subject, detail, prev_hash, hash) VALUES (?,?,?,?,?,?,?)",
                      (ts, actor, action, subject, d, prev, _hash(prev, ts, actor, action, subject, d)))
    return int(cur.lastrowid or 0)


def verify(con: sqlite3.Connection) -> list[str]:
    """Problems found walking the chain from the first row (empty list = intact)."""
    problems: list[str] = []
    prev = GENESIS
    expected_seq = 0
    for r in con.execute("SELECT * FROM audit_log ORDER BY seq"):
        expected_seq += 1
        if r["seq"] != expected_seq:
            problems.append(f"row {r['seq']}: sequence gap (expected {expected_seq}); a row was removed")
            expected_seq = r["seq"]
        if r["prev_hash"] != prev:
            problems.append(f"row {r['seq']}: prev_hash does not match the previous row")
        if r["hash"] != _hash(r["prev_hash"], r["ts"], r["actor"], r["action"], r["subject"], r["detail"]):
            problems.append(f"row {r['seq']}: content does not match its hash (row edited)")
        prev = r["hash"]
    return problems


def rows(con: sqlite3.Connection, limit: int = 200, after_seq: int = 0) -> list[dict[str, Any]]:
    out = []
    for r in con.execute("SELECT seq, ts, actor, action, subject, detail FROM audit_log WHERE seq > ? ORDER BY seq LIMIT ?", (after_seq, limit)):
        out.append({"seq": r["seq"], "ts": r["ts"], "actor": r["actor"], "action": r["action"], "subject": r["subject"], "detail": json.loads(r["detail"])})
    return out
