"""SQLite storage with versioned migrations (docs/12 data model). All SQL is parameterized. WAL, foreign keys on.

The audit log is append-only at the database level: triggers abort UPDATE and DELETE, and each row carries a hash chained to
the previous row (see audit.py), so a deletion or edit made outside the application is detectable.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS: list[tuple[int, str]] = [
    (1, """
CREATE TABLE users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  username TEXT NOT NULL UNIQUE COLLATE NOCASE,
  password_hash TEXT NOT NULL,
  roles TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  failed_logins INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE sessions(
  token_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  csrf TEXT NOT NULL,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE TABLE audit_log(
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  subject TEXT NOT NULL,
  detail TEXT NOT NULL,
  prev_hash TEXT NOT NULL,
  hash TEXT NOT NULL
);
CREATE TRIGGER audit_no_update BEFORE UPDATE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit_log BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TABLE labels(
  label_file_id TEXT PRIMARY KEY,
  product_id TEXT NOT NULL,
  product_name TEXT NOT NULL,
  registrant TEXT NOT NULL DEFAULT '',
  aliases TEXT NOT NULL DEFAULT '[]',
  sha256 TEXT NOT NULL,
  source_url TEXT NOT NULL DEFAULT '',
  accepted_date TEXT,
  versions TEXT NOT NULL DEFAULT '[]',
  synthetic INTEGER NOT NULL DEFAULT 0,
  created_by TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE TABLE submissions(
  submission_id TEXT PRIMARY KEY,
  label_file_id TEXT NOT NULL REFERENCES labels(label_file_id),
  statement_id TEXT NOT NULL,
  label_sha256 TEXT NOT NULL,
  en_text TEXT NOT NULL,
  es_text TEXT NOT NULL,
  author TEXT NOT NULL,
  created_at TEXT NOT NULL,
  state TEXT NOT NULL,
  problems TEXT NOT NULL,
  approvals TEXT NOT NULL,
  rejection TEXT
);
CREATE INDEX submissions_by_label ON submissions(label_file_id, state);
CREATE TABLE official_confirmations(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  label_file_id TEXT NOT NULL REFERENCES labels(label_file_id),
  pair_id TEXT NOT NULL,
  record_json TEXT NOT NULL,
  confirmed_by TEXT NOT NULL,
  confirmed_at TEXT NOT NULL
);
CREATE TABLE packages(
  content_hash TEXT PRIMARY KEY,
  label_file_id TEXT NOT NULL REFERENCES labels(label_file_id),
  built_by TEXT NOT NULL,
  built_at TEXT NOT NULL,
  state TEXT NOT NULL,
  published_by TEXT,
  published_at TEXT,
  body TEXT NOT NULL
);
CREATE TABLE guide_decisions(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_id TEXT NOT NULL,
  status TEXT NOT NULL,
  actor TEXT NOT NULL,
  role TEXT NOT NULL,
  at TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT ''
);
"""),
    (2, """
CREATE TABLE qualifications(
  qualification_id TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id),
  kind TEXT NOT NULL CHECK(kind IN ('translator','reviewer','adjudicator')),
  credential_reference TEXT NOT NULL,
  verified_by TEXT NOT NULL,
  verified_at TEXT NOT NULL,
  active INTEGER NOT NULL DEFAULT 1,
  revoked_by TEXT,
  revoked_at TEXT,
  UNIQUE(user_id, kind, credential_reference)
);
CREATE INDEX qualifications_by_user ON qualifications(user_id, kind, active);
CREATE TABLE translation_requests(
  request_id TEXT PRIMARY KEY,
  label_file_id TEXT NOT NULL REFERENCES labels(label_file_id),
  statement_id TEXT NOT NULL,
  translator_user_id INTEGER NOT NULL REFERENCES users(id),
  reviewer_user_id INTEGER NOT NULL REFERENCES users(id),
  assigned_by TEXT NOT NULL,
  assigned_at TEXT NOT NULL,
  state TEXT NOT NULL,
  CHECK(translator_user_id <> reviewer_user_id)
);
CREATE INDEX requests_by_label ON translation_requests(label_file_id, state);
ALTER TABLE submissions ADD COLUMN request_id TEXT REFERENCES translation_requests(request_id);
ALTER TABLE submissions ADD COLUMN assigned_reviewer TEXT;
ALTER TABLE submissions ADD COLUMN translator_qualification TEXT REFERENCES qualifications(qualification_id);
ALTER TABLE submissions ADD COLUMN reviewer_qualification TEXT REFERENCES qualifications(qualification_id);
ALTER TABLE submissions ADD COLUMN review TEXT;
ALTER TABLE submissions ADD COLUMN adjudication TEXT;
"""),
    (3, """
CREATE TABLE source_documents(
  document_id TEXT PRIMARY KEY,
  product_id TEXT NOT NULL,
  label_file_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  document_date TEXT NOT NULL,
  approval_notation_date TEXT,
  page_start INTEGER NOT NULL,
  page_end INTEGER NOT NULL,
  source_url TEXT NOT NULL,
  sha256 TEXT NOT NULL,
  bytes INTEGER NOT NULL,
  provenance_note TEXT NOT NULL,
  imported_at TEXT NOT NULL
);
CREATE TABLE source_candidates(
  pair_id TEXT PRIMARY KEY,
  product_id TEXT NOT NULL,
  label_file_id TEXT NOT NULL,
  source_document_id TEXT NOT NULL REFERENCES source_documents(document_id),
  page INTEGER NOT NULL,
  table_no INTEGER NOT NULL,
  row_no INTEGER NOT NULL,
  section_id TEXT NOT NULL,
  en_text TEXT NOT NULL,
  es_text TEXT NOT NULL,
  en_sha256 TEXT NOT NULL,
  es_sha256 TEXT NOT NULL,
  unmapped_glyphs INTEGER NOT NULL,
  proposed_by TEXT NOT NULL,
  status TEXT NOT NULL,
  first_review TEXT,
  independent_review TEXT,
  disagreement TEXT,
  adjudication TEXT,
  worker_display_eligible INTEGER NOT NULL DEFAULT 0,
  imported_at TEXT NOT NULL
);
CREATE INDEX candidates_by_label_status ON source_candidates(label_file_id, status);
"""),
]


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, isolation_level=None, check_same_thread=False)  # explicit transactions below
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA busy_timeout = 5000")
    return con


_TS = re.compile(r"^[0-9T:+\-.Z]{10,40}$")


def migrate(con: sqlite3.Connection, now: Callable[[], str]) -> list[int]:
    """Apply pending migrations in order, each in one transaction together with its bookkeeping row."""
    con.execute("CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL)")
    have = {r["version"] for r in con.execute("SELECT version FROM schema_migrations")}
    applied: list[int] = []
    for version, sql in MIGRATIONS:
        if version in have:
            continue
        ts = now()
        if not _TS.match(ts) or not isinstance(version, int):
            raise ValueError("migration timestamp is not an ISO-8601 string")
        try:
            con.executescript(f"BEGIN IMMEDIATE;\n{sql}\nINSERT INTO schema_migrations(version, applied_at) VALUES ({int(version)}, '{ts}');\nCOMMIT;")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        applied.append(version)
    return applied


@contextmanager
def tx(con: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """One atomic write transaction."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    else:
        con.execute("COMMIT")
