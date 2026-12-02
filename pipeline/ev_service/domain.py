"""Review-service domain logic. Framework-free: the HTTP layer calls these and maps `DomainError` to a status code.

Every state change runs in one write transaction together with its audit row. Authorization is checked here (roles), not only in the
routes, so a second front end could not bypass it. Spanish safety text is never produced: it is stored when a person submits it,
and published only through ev_pipeline.translate.package after it has passed the gate.
"""

from __future__ import annotations

import json
import secrets
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

from ev_pipeline.extract.label import LabelExtraction, extract_label
from ev_pipeline.labels.service import LabelService
from ev_pipeline.ppls.client import EpaSession
from ev_pipeline.guide.verify import apply_verification
from ev_pipeline.snapshot.store import SnapshotCorrupt, SnapshotError, SnapshotStore
from ev_pipeline.translate import workflow as wf
from ev_pipeline.translate.build import build_label_package, build_records
from ev_pipeline.translate.official_label import OfficialDocument, OfficialPair, confirm, find_pairs, records_from_pairs
from ev_pipeline.translate.package import validate_package
from ev_pipeline.translate.records import Provenance, RecordInvariantError, TranslationRecord, text_sha
from ev_pipeline.translate.status import ALL_STATUSES
from ev_pipeline.util import canonical_json, portable_canonical, pretty_json, sha256_bytes, sha256_text
from ev_service import audit
from ev_service.config import Settings
from ev_service.db import tx
from ev_service.projections import (
    REVIEWER_CLASS,
    audit_statement,
    can_read_internal_record,
    internal_record,
    project_submission,
)
from ev_service.security import QUALIFICATION_ROLE, Session

STATE_ORDER = ("SUBMITTED", "APPROVED", "REJECTED", "DISAGREEMENT", "STALE", "SUPERSEDED")


class DomainError(Exception):
    def __init__(self, status: int, message: str, extra: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra or {}


def need(sess: Session, *roles: str) -> None:
    """Role gate (D-07). There is NO implicit administrator pass: an action needs one of the roles named, and `admin` is accepted only
    where a route names it. Reviewer, approver, adjudicator, auditor and guide-reviewer authority is never inherited from `admin`."""
    if not (sess.user.roles & set(roles)):
        raise DomainError(403, f"requires one of the roles: {', '.join(roles)}")


# Read-side role table (docs/12-api-contracts.md §6). Least privilege by what each role does with the data: a translator needs the
# statements and the page they sit on, but not the printed Spanish of a bilingual label (official-pairs, restricted page images);
# reviewers need the pairings and the queue; publishers need packages; guide entries are for guide reviewers and auditors.
# `admin` is listed only where an operator needs the data to do the administrative work (ingest a label, assign a statement, see service
# status). It is not listed for reviews, Spanish material, packages, guide entries or the audit log (D-07).
READ_ROLES: dict[str, tuple[str, ...]] = {
    "labels": ("admin", "translator", "approver", "adjudicator", "publisher", "auditor"),
    "statements": ("admin", "translator", "approver", "adjudicator", "publisher", "auditor"),
    "official-pairs": ("approver", "adjudicator", "auditor"),
    "pages": ("translator", "approver", "adjudicator", "auditor"),
    "submissions": ("translator", "approver", "adjudicator", "auditor"),
    "guide-entries": ("guide_reviewer", "auditor"),
    "packages": ("publisher", "auditor"),
    "dashboard": ("admin", "approver", "adjudicator", "publisher", "guide_reviewer", "auditor"),
    "export-statements": ("approver", "adjudicator", "publisher", "auditor"),
}


def need_read(sess: Session, resource: str) -> None:
    need(sess, *READ_ROLES[resource])




def actor_of(sess: Session) -> wf.Actor:
    return wf.Actor(sess.user.username, frozenset(sess.user.roles))


@dataclass
class Review:
    con: sqlite3.Connection
    s: Settings
    snaps: SnapshotStore

    def __post_init__(self) -> None:
        # N12: an extraction embeds its label file id (every item id and every statement's provenance carries it), so the cache identity is the pair
        # (label file id, PDF SHA-256), validated on every read. Two labels with identical bytes therefore never share an entry; the deduplication
        # that remains is the preserved PDF snapshot, which carries no label-specific output.
        self._ex_cache: dict[tuple[str, str], LabelExtraction] = {}

    # ------------------------------------------------------------------ EPA ingestion (internal operator tool; worker devices never call EPA)
    def epa_lookup(self, sess: Session, query_reg_no: str) -> dict[str, Any]:
        need(sess, "admin")
        with EpaSession() as epa:
            result = LabelService(epa, self.snaps, now=self.s.clock).lookup(query_reg_no)
        products = [_product_view(product) for product in result.products]
        with tx(self.con):
            audit.record(self.con, self.s.clock(), sess.user.username, "EPA_PRODUCT_LOOKUP", f"regno:{query_reg_no}",
                         {"state": result.state, "products": [p["productId"] for p in products], "fromCache": result.from_cache})
        return {"queryRegNo": result.query, "state": result.state, "detail": result.detail, "fromCache": result.from_cache,
                "resolution": None if result.resolution is None else {"kind": result.resolution.kind, "requiresConfirmation": result.resolution.requires_confirmation,
                    "preselected": result.resolution.preselected, "message": result.resolution.message,
                    "candidates": [c.__dict__ for c in result.resolution.candidates]}, "products": products}

    def epa_ingest(self, sess: Session, query_reg_no: str, product_id: str, label_file_id: str) -> dict[str, Any]:
        need(sess, "admin")
        with EpaSession() as epa:
            service = LabelService(epa, self.snaps, now=self.s.clock)
            lookup = service.lookup(query_reg_no)
            product = next((item for item in lookup.products if item.product_id == product_id), None)
            if product is None:
                raise DomainError(409, "the selected product is not one of the exact EPA results for this query")
            label = next((item for item in product.label_files if item.label_file_id == label_file_id), None)
            if label is None:
                raise DomainError(409, "the selected label version is not listed for this exact product")
            fetched = service.fetch_label(product, label_file_id)
        if not fetched.usable or fetched.data is None or fetched.label is None:
            raise DomainError(422, f"the exact EPA label cannot be processed: {fetched.state}: {fetched.detail}")
        return self.ingest_label(
            sess, fetched.data, label_file_id=fetched.label.label_file_id, product_id=product.product_id,
            product_name=product.product_name, registrant=product.registrant,
            aliases=sorted({product.product_id, product.query_reg_no, *(t["previous_eparegno"] for t in product.transfers)}),
            source_url=fetched.url, accepted_date=fetched.label.accepted_date,
            versions=[item.label_file_id for item in sorted(product.label_files, key=lambda item: (item.accepted_date, item.label_file_id), reverse=True)],
            synthetic=False,
        )

    # ------------------------------------------------------------------ labels
    def ingest_label(self, sess: Session, pdf: bytes, *, label_file_id: str, product_id: str, product_name: str, registrant: str = "",
                     aliases: list[str] | None = None, source_url: str = "", accepted_date: str | None = None,
                     versions: list[str] | None = None, synthetic: bool = False) -> dict[str, Any]:
        need(sess, "admin")
        if not pdf.startswith(b"%PDF"):
            raise DomainError(422, "the upload is not a PDF")
        if len(pdf) > self.s.max_upload_bytes:
            raise DomainError(413, "the upload is too large")
        sha = sha256_bytes(pdf)
        row = self.con.execute("SELECT sha256 FROM labels WHERE label_file_id = ?", (label_file_id,)).fetchone()
        if row is not None and row["sha256"] != sha:
            raise DomainError(409, "this label file id already exists with different content; label files are immutable")
        try:
            ex = extract_label(pdf, label_file_id)
        except Exception as exc:  # unreadable or hostile PDF: refuse, do not store
            raise DomainError(422, f"the PDF could not be read: {type(exc).__name__}") from exc
        now = self.s.clock()
        ref = self.snaps.put("label-pdf", label_file_id, pdf, source_url=source_url or "upload", fetched_at=now, meta={"uploadedBy": sess.user.username})
        with tx(self.con):
            if row is None:
                self.con.execute(
                    "INSERT INTO labels(label_file_id, product_id, product_name, registrant, aliases, sha256, source_url, accepted_date, versions, synthetic, created_by, created_at)"
                    " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (label_file_id, product_id, product_name, registrant, json.dumps(sorted(set(aliases or [product_id]))), sha, source_url, accepted_date,
                     json.dumps(versions or [label_file_id]), int(synthetic), sess.user.username, now))
            audit.record(self.con, now, sess.user.username, "LABEL_INGESTED", f"label:{label_file_id}",
                         {"sha256": sha, "bytes": len(pdf), "synthetic": synthetic, "unreadablePages": ex.unreadable_pages, "snapshotSeq": ref.seq})
        self._store_extraction(label_file_id, sha, ex)
        return self.label_summary(label_file_id)

    def _label_row(self, label_file_id: str) -> sqlite3.Row:
        row = self.con.execute("SELECT * FROM labels WHERE label_file_id = ?", (label_file_id,)).fetchone()
        if row is None:
            raise DomainError(404, "no such label")
        return cast(sqlite3.Row, row)

    @staticmethod
    def _extraction_matches(ex: LabelExtraction, label_file_id: str, sha: str) -> bool:
        """Does `ex` really belong to this label and these bytes? The embedded label id, the embedded PDF hash and every item id must agree."""
        prefix = f"{label_file_id}:"
        return ex.label_file_id == label_file_id and ex.sha256 == sha and all(item.item_id.startswith(prefix) for item in ex.items)

    def _store_extraction(self, label_file_id: str, sha: str, ex: LabelExtraction) -> None:
        """Cache an extraction under its identity. An extraction that does not match that identity is never stored."""
        if not self._extraction_matches(ex, label_file_id, sha):
            raise DomainError(500, "the extraction does not belong to this label and file; it was not cached")
        self._ex_cache[(label_file_id, sha)] = ex

    def invalidate_extractions(self, label_file_id: str | None = None) -> None:
        """Drop the cached extractions of one label, or of every label."""
        if label_file_id is None:
            self._ex_cache.clear()
        else:
            for key in [key for key in self._ex_cache if key[0] == label_file_id]:
                del self._ex_cache[key]

    def extraction(self, label_file_id: str) -> LabelExtraction:
        row = self._label_row(label_file_id)
        key = (label_file_id, str(row["sha256"]))
        cached = self._ex_cache.get(key)
        if cached is not None:
            if self._extraction_matches(cached, label_file_id, key[1]):
                return cached
            del self._ex_cache[key]  # stale or mismatched identity: never serve it; rebuild from the preserved file below
        ref = self.snaps.latest("label-pdf", label_file_id)
        if ref is None:
            raise DomainError(500, "the stored label file is missing")
        try:
            data = self.snaps.get(ref)
        except SnapshotCorrupt as exc:
            raise DomainError(500, "the stored label file failed its integrity check") from exc
        except SnapshotError as exc:
            raise DomainError(500, "the stored label file could not be read") from exc
        if sha256_bytes(data) != row["sha256"]:
            raise DomainError(500, "the stored label file does not match the recorded hash")
        ex = extract_label(data, label_file_id)
        self._store_extraction(label_file_id, key[1], ex)
        return ex

    def label_summary(self, label_file_id: str) -> dict[str, Any]:
        r = self._label_row(label_file_id)
        return {"labelFileId": r["label_file_id"], "productId": r["product_id"], "productName": r["product_name"], "registrant": r["registrant"],
                "aliases": json.loads(r["aliases"]), "sha256": r["sha256"], "sourceUrl": r["source_url"], "acceptedDate": r["accepted_date"],
                "versions": json.loads(r["versions"]), "synthetic": bool(r["synthetic"]), "createdBy": r["created_by"], "createdAt": r["created_at"]}

    def list_labels(self) -> list[dict[str, Any]]:
        return [self.label_summary(r["label_file_id"]) for r in self.con.execute("SELECT label_file_id FROM labels ORDER BY label_file_id")]

    # ------------------------------------------------------------------ guide
    def guide_entries(self) -> list[dict[str, Any]]:
        path = self.s.guide_dir / "entries.json"
        if not path.exists():
            return []
        return list(json.loads(path.read_text(encoding="utf-8"))["entries"])

    # ------------------------------------------------------------------ statements (reviewer view)
    def _submissions(self, label_file_id: str) -> list[wf.Submission]:
        subs = []
        for r in self.con.execute("SELECT * FROM submissions WHERE label_file_id = ? ORDER BY created_at, submission_id", (label_file_id,)):
            sub = _to_submission(r)
            subs.append(sub)
        return subs

    def _confirmed(self, label_file_id: str) -> list[TranslationRecord]:
        out = []
        for r in self.con.execute("SELECT record_json FROM official_confirmations WHERE label_file_id = ? ORDER BY id", (label_file_id,)):
            out.append(_record_from_json(json.loads(r["record_json"])))
        return out

    def _live_submissions(self, label_file_id: str, ex: LabelExtraction) -> list[wf.Submission]:
        """Latest submission per statement that is still live; marks SUBMITTED/APPROVED ones STALE if their label or text changed."""
        by_stmt: dict[str, wf.Submission] = {}
        text_of = {i.item_id: i for i in ex.items if i.kind == "STATEMENT"}
        for sub in self._submissions(label_file_id):  # oldest first, so the newest live submission for a statement wins
            if sub.state == "SUPERSEDED":
                continue
            it = text_of.get(sub.statement_id)
            if it is not None:
                wf.revalidate(sub, ex.sha256, text_sha(it.text))  # in memory only; the stored state changes when someone acts on it
            by_stmt[sub.statement_id] = sub
        return list(by_stmt.values())

    def records(self, label_file_id: str) -> tuple[LabelExtraction, list[TranslationRecord]]:
        ex = self.extraction(label_file_id)
        recs = build_records(ex, self.guide_entries(), submissions=self._live_submissions(label_file_id, ex), confirmed_official=self._confirmed(label_file_id))
        return ex, recs

    def statements(self, label_file_id: str, sess: Session | None = None) -> dict[str, Any]:
        """The statements of a label as `sess` may read them. Everyone with read access gets the WORKER projection (source English, status, published
        Spanish, allowlisted source: no identity, qualification id, note or alternative text; DEC-036). Candidates, ids and reasons are reviewer-class
        data (records.py: a candidate is reviewer-only); a human submission's candidate is projected through `project_submission`; the INTERNAL record
        of an eligible statement (`internal`) goes only to a session that `can_read_internal_record`. No session means the worker projection only."""
        ex, recs = self.records(label_file_id)
        reviewer_class = sess is not None and bool(sess.user.roles & REVIEWER_CLASS)
        out = []
        for r in recs:
            d = r.published()
            if reviewer_class and sess is not None:
                d.update({"ids": r.ids, "reasons": r.reasons, "candidate": self._visible_candidate(r.candidate, sess)})
                internal = self._visible_internal(r, sess)
                if internal is not None:
                    d["internal"] = internal
            out.append(d)
        return {"label": self.label_summary(label_file_id), "complete": ex.complete, "unreadablePages": ex.unreadable_pages, "statements": out,
                "extractionCounts": ex.counts()}

    def _visible_internal(self, record: TranslationRecord, sess: Session) -> dict[str, Any] | None:
        """InternalReviewProjection of an eligible statement, or None. The unprojected source (identities, notes, qualification ids) is never part
        of the worker projection; it is returned here only to the sessions the blind-review rules allow."""
        kind = str(record.source.get("kind", ""))
        view = self.submission_view(str(record.source["submissionId"])) if kind == "HUMAN" and record.source.get("submissionId") else None
        if not can_read_internal_record(kind, sess, view):
            return None
        return internal_record(record.source, record.approvals)

    def audit_records(self, sess: Session, label_file_id: str) -> dict[str, Any]:
        """RestrictedAuditProjection: the complete internal record of a label for an auditor. Requires the explicit `auditor` role; `admin` does not
        qualify. Includes the qualification rows the records refer to, so the evidence behind a decision can be audited."""
        need(sess, "auditor")
        _, recs = self.records(label_file_id)
        rows = [self.submission_view(r["submission_id"]) for r in self.con.execute("SELECT submission_id FROM submissions WHERE label_file_id=? ORDER BY created_at, submission_id", (label_file_id,))]
        statements = []
        referenced: set[str] = set()
        for r in recs:
            published = r.published()
            mine = [v for v in rows if v["statementId"] in r.ids]
            for v in mine:
                referenced |= {q for q in (v["translatorQualification"], v["reviewerQualification"]) if q}
                for part in (v["review"], v["adjudication"]):
                    if part and part.get("qualification"):
                        referenced.add(part["qualification"])
            statements.append(audit_statement(r.statement_id, r.en_text, r.status, r.es_text, published.get("source"),
                                              r.source if r.source else None, r.approvals, r.candidate, r.reasons, mine))
        qualifications = []
        for qid in sorted(referenced):
            q = self.con.execute("SELECT q.*, u.username AS holder FROM qualifications q JOIN users u ON u.id=q.user_id WHERE q.qualification_id=?", (qid,)).fetchone()
            if q is not None:
                qualifications.append({"qualificationId": q["qualification_id"], "holder": q["holder"], "kind": q["kind"], "credentialReference": q["credential_reference"],
                                       "verifiedBy": q["verified_by"], "verifiedAt": q["verified_at"], "active": bool(q["active"]), "revokedBy": q["revoked_by"], "revokedAt": q["revoked_at"]})
        confirmations = [{"pairId": c["pair_id"], "confirmedBy": c["confirmed_by"], "confirmedAt": c["confirmed_at"]}
                         for c in self.con.execute("SELECT pair_id, confirmed_by, confirmed_at FROM official_confirmations WHERE label_file_id=? ORDER BY id", (label_file_id,))]
        with tx(self.con):
            audit.record(self.con, self.s.clock(), sess.user.username, "AUDIT_RECORDS_READ", f"label:{label_file_id}", {"statements": len(statements)})
        return {"label": self.label_summary(label_file_id), "statements": statements, "qualifications": qualifications, "officialConfirmations": confirmations}

    def _visible_candidate(self, candidate: dict[str, Any] | None, sess: Session) -> dict[str, Any] | None:
        if candidate is None or candidate.get("origin") != "HUMAN_SUBMISSION":
            return candidate  # official-label and guide candidates are reviewer-class data, and only reviewer-class sessions reach here
        projected = project_submission(self.submission_view(str(candidate["submissionId"])), sess)
        if projected is None:
            return None
        return {**candidate, "es_text": projected["es"], "review": projected["review"]}

    # ------------------------------------------------------------------ qualifications and assignments (all records are entered by authenticated humans)
    def add_qualification(self, sess: Session, user_id: int, kind: str, credential_reference: str) -> dict[str, Any]:
        need(sess, "admin")
        if kind not in ("translator", "reviewer", "adjudicator") or not credential_reference.strip():
            raise DomainError(422, "qualification kind and credential reference are required")
        user = self.con.execute("SELECT id, username, roles, active FROM users WHERE id = ?", (user_id,)).fetchone()
        if user is None or not user["active"]:
            raise DomainError(404, "no active user")
        if user["id"] == sess.user.id or user["username"].casefold() == sess.user.username.casefold():
            now = self.s.clock()
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "QUALIFICATION_REFUSED", f"user:{user['username']}", {"kind": kind, "refusal": "self-issued"})
            raise DomainError(403, "a qualification cannot be recorded for yourself: it must be recorded by a different person (D-07)")
        required_role = QUALIFICATION_ROLE[kind]
        if required_role not in json.loads(user["roles"]):
            raise DomainError(409, f"the user does not have the {required_role} role")
        reference = credential_reference.strip()
        now = self.s.clock()
        # Lifecycle (N3): records are history. A retired or revoked record is never reactivated, and the same credential reference is not recorded
        # twice for one person and kind. Whether it may be reissued is an owner decision (DEC-033), so it is refused with a defined 409, not a 500.
        same_reference = self.con.execute("SELECT active, revoked_by FROM qualifications WHERE user_id=? AND kind=? AND credential_reference=?", (user_id, kind, reference)).fetchone()
        active = self.con.execute("SELECT 1 FROM qualifications WHERE user_id=? AND kind=? AND active=1 LIMIT 1", (user_id, kind)).fetchone()
        refusal: str | None = None
        if same_reference is not None and same_reference["active"]:
            refusal = f"this person already has an active {kind} qualification with that credential reference"
        elif same_reference is not None:
            word = "revoked" if same_reference["revoked_by"] else "retired"
            refusal = (f"a {kind} qualification with that credential reference was {word}; it is kept as history and is not reactivated, and "
                       "reissuing the same reference is not permitted until the owner decides the renewal rule (DEC-033)")
        elif active is not None:
            refusal = f"this person already has an active {kind} qualification; a second active one is not recorded"
        if refusal is not None:
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "QUALIFICATION_REFUSED", f"user:{user['username']}", {"kind": kind, "refusal": "duplicate or retired reference" if same_reference is not None else "an active qualification exists"})
            raise DomainError(409, refusal)
        qid = f"qual-{sha256_bytes(f'{user_id}|{kind}|{reference}|{now}'.encode())[:16]}"
        try:
            with tx(self.con):
                self.con.execute("INSERT INTO qualifications(qualification_id,user_id,kind,credential_reference,verified_by,verified_at) VALUES (?,?,?,?,?,?)",
                                 (qid, user_id, kind, reference, sess.user.username, now))
                audit.record(self.con, now, sess.user.username, "QUALIFICATION_RECORDED", f"qualification:{qid}",
                             {"user": user["username"], "kind": kind, "credentialReference": reference})
        except sqlite3.IntegrityError as exc:  # a uniqueness constraint the checks above did not foresee: a defined conflict, never a 500
            raise DomainError(409, "this qualification conflicts with an existing record and was not recorded") from exc
        return {"qualificationId": qid, "username": user["username"], "kind": kind, "credentialReference": reference,
                "recordedBy": sess.user.username, "recordedAt": now, "active": True}

    def _qualification(self, username: str, kind: str) -> sqlite3.Row | None:
        """The newest active qualification that still counts: the holder is active, STILL HOLDS the matching role (removing and later
        re-granting a role does not revive an old record without a new one), and it was not issued by the holder (compared with casefold in
        Python, so a legacy self-issued row with non-ASCII letters is caught too)."""
        required_role = QUALIFICATION_ROLE[kind]
        for row in self.con.execute(
                "SELECT q.*, u.username AS holder, u.roles AS holder_roles FROM qualifications q JOIN users u ON u.id=q.user_id "
                "WHERE u.username=? AND q.kind=? AND q.active=1 AND u.active=1 ORDER BY q.verified_at DESC, q.rowid DESC", (username, kind)):
            if row["verified_by"].casefold() == row["holder"].casefold() or required_role not in json.loads(row["holder_roles"]):
                continue
            return cast("sqlite3.Row", row)
        return None

    def _require_qualification(self, sess: Session, kind: str) -> sqlite3.Row:
        """A review action needs a role AND an active qualification recorded by someone else (D-07). The role alone is not enough."""
        q = self._qualification(sess.user.username, kind)
        if q is None:
            raise DomainError(403, f"an active {kind} qualification, recorded by a different person, is required")
        return q

    def create_translation_request(self, sess: Session, label_file_id: str, statement_id: str,
                                   translator: str, reviewer: str) -> dict[str, Any]:
        need(sess, "admin")
        if translator.casefold() == reviewer.casefold():
            raise DomainError(409, "translator and reviewer must be different people")
        if sess.user.username.casefold() in {translator.casefold(), reviewer.casefold()}:
            raise DomainError(409, "the person who makes an assignment cannot be the translator or the reviewer of it")
        ex = self.extraction(label_file_id)
        if not any(item.item_id == statement_id and item.kind == "STATEMENT" and item.lang != "es" for item in ex.items):
            raise DomainError(404, "no such English statement in this label")
        tr = self.con.execute("SELECT id, username FROM users WHERE username=? AND active=1", (translator,)).fetchone()
        rr = self.con.execute("SELECT id, username FROM users WHERE username=? AND active=1", (reviewer,)).fetchone()
        tq, rq = self._qualification(translator, "translator"), self._qualification(reviewer, "reviewer")
        if tr is None or rr is None or tq is None or rq is None:
            raise DomainError(409, "both assigned people need active accounts and recorded qualifications")
        now = self.s.clock()
        # Random, not derived from the second-resolution clock: two assignments of one statement in the same second must not collide.
        request_id = f"req-{secrets.token_hex(8)}"
        with tx(self.con):
            self.con.execute("INSERT INTO translation_requests(request_id,label_file_id,statement_id,translator_user_id,reviewer_user_id,assigned_by,assigned_at,state) "
                             "VALUES (?,?,?,?,?,?,?,'ASSIGNED')", (request_id, label_file_id, statement_id, tr["id"], rr["id"], sess.user.username, now))
            audit.record(self.con, now, sess.user.username, "TRANSLATION_ASSIGNED", f"request:{request_id}",
                         {"labelFileId": label_file_id, "statementId": statement_id, "translator": translator, "reviewer": reviewer,
                          "translatorQualification": tq["qualification_id"], "reviewerQualification": rq["qualification_id"]})
        return self.translation_request_view(request_id)

    def translation_request_view(self, request_id: str) -> dict[str, Any]:
        row = self.con.execute("SELECT r.*, t.username AS translator, v.username AS reviewer FROM translation_requests r "
                               "JOIN users t ON t.id=r.translator_user_id JOIN users v ON v.id=r.reviewer_user_id WHERE r.request_id=?", (request_id,)).fetchone()
        if row is None:
            raise DomainError(404, "no such translation request")
        return {"requestId": row["request_id"], "labelFileId": row["label_file_id"], "statementId": row["statement_id"],
                "translator": row["translator"], "reviewer": row["reviewer"], "assignedBy": row["assigned_by"],
                "assignedAt": row["assigned_at"], "state": row["state"]}

    # ------------------------------------------------------------------ human translations
    def submit(self, sess: Session, request_id: str, es_text: str) -> dict[str, Any]:
        need(sess, "translator")
        request = self.con.execute("SELECT r.*, t.username AS translator, v.username AS reviewer FROM translation_requests r "
                                   "JOIN users t ON t.id=r.translator_user_id JOIN users v ON v.id=r.reviewer_user_id WHERE r.request_id=?", (request_id,)).fetchone()
        if request is None:
            raise DomainError(404, "no such translation request")
        if request["translator"].casefold() != sess.user.username.casefold():
            raise DomainError(403, "only the assigned translator can submit this request")
        if request["state"] not in ("ASSIGNED", "CHANGES_REQUESTED"):
            raise DomainError(409, f"request is {request['state']}, not open for submission")
        label_file_id, statement_id = request["label_file_id"], request["statement_id"]
        tq, rq = self._qualification(request["translator"], "translator"), self._qualification(request["reviewer"], "reviewer")
        if tq is None or rq is None:
            raise DomainError(409, "an assigned qualification is no longer active")
        ex = self.extraction(label_file_id)
        it = next((i for i in ex.items if i.item_id == statement_id and i.kind == "STATEMENT" and i.lang != "es"), None)
        if it is None:
            raise DomainError(404, "the assigned English statement is no longer in this label")
        if len(es_text) > 4000:
            raise DomainError(422, "the translation is too long")
        now = self.s.clock()
        prov = Provenance(ex.label_file_id, ex.sha256, it.item_id, it.page, it.lines[0][2] if it.lines else (0.0, 0.0, 0.0, 0.0))
        try:
            sub = wf.submit(f"sub-{sha256_bytes((request_id + es_text + now + sess.user.username).encode())[:16]}", actor_of(sess), prov, it.text, es_text, now,
                            request_id=request_id, assigned_reviewer=request["reviewer"], translator_qualification=tq["qualification_id"],
                            reviewer_qualification=rq["qualification_id"])
        except wf.WorkflowError as exc:
            raise DomainError(403, str(exc)) from exc
        with tx(self.con):
            for r in self.con.execute("SELECT * FROM submissions WHERE label_file_id=? AND statement_id=? AND state IN ('SUBMITTED','APPROVED','DISAGREEMENT')",
                                      (label_file_id, statement_id)).fetchall():
                old = _to_submission(r)
                wf.supersede(old, sub)
                self.con.execute("UPDATE submissions SET state=? WHERE submission_id=?", (old.state, old.submission_id))
            self._insert_submission(label_file_id, sub)
            self.con.execute("UPDATE translation_requests SET state='SUBMITTED' WHERE request_id=?", (request_id,))
            audit.record(self.con, now, sess.user.username, "TRANSLATION_SUBMITTED", f"submission:{sub.submission_id}",
                         {"requestId": request_id, "labelFileId": label_file_id, "statementId": statement_id, "enSha256": sub.en_sha256,
                          "esSha256": sub.es_sha256, "problems": [p.code for p in sub.problems]})
        return self.view_for(sess, sub.submission_id)

    def _insert_submission(self, label_file_id: str, sub: wf.Submission) -> None:
        self.con.execute("INSERT INTO submissions(submission_id,label_file_id,statement_id,label_sha256,en_text,es_text,author,created_at,state,problems,approvals,rejection,request_id,assigned_reviewer,translator_qualification,reviewer_qualification,review,adjudication)"
                         " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (sub.submission_id, label_file_id, sub.statement_id, sub.label_sha256, sub.en_text, sub.es_text, sub.author, sub.created_at, sub.state,
                          json.dumps([p.__dict__ for p in sub.problems]), json.dumps(sub.approvals), json.dumps(sub.rejection) if sub.rejection else None,
                          sub.request_id, sub.assigned_reviewer, sub.translator_qualification, sub.reviewer_qualification,
                          json.dumps(sub.review) if sub.review else None, json.dumps(sub.adjudication) if sub.adjudication else None))

    def _load_submission(self, submission_id: str) -> tuple[wf.Submission, str]:
        r = self.con.execute("SELECT * FROM submissions WHERE submission_id = ?", (submission_id,)).fetchone()
        if r is None:
            raise DomainError(404, "no such submission")
        return _to_submission(r), r["label_file_id"]

    def submission_view(self, submission_id: str) -> dict[str, Any]:
        sub, label = self._load_submission(submission_id)
        return {"submissionId": sub.submission_id, "requestId": sub.request_id, "labelFileId": label, "statementId": sub.statement_id,
                "en": sub.en_text, "es": sub.es_text, "author": sub.author, "assignedReviewer": sub.assigned_reviewer,
                "translatorQualification": sub.translator_qualification, "reviewerQualification": sub.reviewer_qualification,
                "createdAt": sub.created_at, "state": sub.state, "problems": [p.__dict__ for p in sub.problems],
                "review": sub.review, "adjudication": sub.adjudication, "approvals": sub.approvals, "rejection": sub.rejection}

    def list_submissions(self, state: str | None = None) -> list[dict[str, Any]]:
        q = "SELECT submission_id FROM submissions"
        args: tuple[str, ...] = ()
        if state:
            q, args = q + " WHERE state = ?", (state,)
        return [self.submission_view(r["submission_id"]) for r in self.con.execute(q + " ORDER BY created_at, submission_id", args)]

    def visible_submissions(self, sess: Session, state: str | None = None) -> list[dict[str, Any]]:
        """Submissions this session may read (D-08). Blind review: each side sees only its own side of a pair.

        - auditor: all (but an auditor's own authored submissions are still blind). `admin` has no read access to submissions (D-07).
        - translator: own submissions only, without the reviewer's alternative text, note or identity before release.
        - approver: the submissions assigned to them as the independent reviewer.
        - adjudicator: disagreements and decided adjudications (both texts are needed to choose).
        A person holding several roles sees the union, except that the author rule always wins for their own submissions (`project_submission`).
        """
        need_read(sess, "submissions")
        projected = (project_submission(view, sess) for view in self.list_submissions(state))
        return [view for view in projected if view is not None]

    def view_for(self, sess: Session, submission_id: str) -> dict[str, Any]:
        """The response body of a write action: the submission as this session may read it."""
        view = self.submission_view(submission_id)
        return project_submission(view, sess) or {"submissionId": submission_id, "state": view["state"]}

    def check_page_access(self, sess: Session, label_file_id: str) -> None:
        """Page images (D-08). A label that carries a restricted bilingual source packet is reviewer-only: its pages show printed Spanish."""
        need_read(sess, "pages")
        restricted = self.con.execute("SELECT 1 FROM source_documents WHERE label_file_id=? UNION SELECT 1 FROM source_candidates WHERE label_file_id=? LIMIT 1",
                                      (label_file_id, label_file_id)).fetchone()
        if restricted is not None:
            need(sess, "approver", "adjudicator", "auditor")

    def decide(self, sess: Session, submission_id: str, decision: str, *, ack: bool = False, note: str = "", reason: str = "",
               reviewer_text: str = "") -> dict[str, Any]:
        need(sess, "approver")
        if self._qualification(sess.user.username, "reviewer") is None:
            with tx(self.con):
                audit.record(self.con, self.s.clock(), sess.user.username, f"TRANSLATION_{decision.upper()}_REFUSED", f"submission:{submission_id}",
                             {"refusal": "no active reviewer qualification recorded by a different person"})
            raise DomainError(403, "an active reviewer qualification, recorded by a different person, is required")
        sub, label = self._load_submission(submission_id)
        if sub.request_id is None:
            raise DomainError(409, "submission is not bound to an assigned translation request")
        ex = self.extraction(label)
        it = next((i for i in ex.items if i.item_id == sub.statement_id and i.kind == "STATEMENT"), None)
        now = self.s.clock()
        err: wf.WorkflowError | None = None
        try:
            if decision == "approve":
                wf.approve(sub, actor_of(sess), now, current_label_sha256=ex.sha256, current_en_sha256=text_sha(it.text) if it else "", ack_warnings=ack, note=note)
            elif decision == "reject":
                wf.reject(sub, actor_of(sess), now, reason)
            elif decision == "disagree":
                wf.disagree(sub, actor_of(sess), now, reviewer_text, note)
            else:
                raise DomainError(422, "decision must be approve, reject or disagree")
        except wf.WorkflowError as exc:
            err = exc
        with tx(self.con):
            self.con.execute("UPDATE submissions SET state=?, es_text=?, problems=?, approvals=?, rejection=?, review=?, adjudication=? WHERE submission_id=?",
                             (sub.state, sub.es_text, json.dumps([p.__dict__ for p in sub.problems]), json.dumps(sub.approvals),
                              json.dumps(sub.rejection) if sub.rejection else None, json.dumps(sub.review) if sub.review else None,
                              json.dumps(sub.adjudication) if sub.adjudication else None, submission_id))
            if err is None:
                request_state = {"APPROVED": "APPROVED", "REJECTED": "REJECTED", "DISAGREEMENT": "DISAGREEMENT"}.get(sub.state, sub.state)
                self.con.execute("UPDATE translation_requests SET state=? WHERE request_id=?", (request_state, sub.request_id))
            audit.record(self.con, now, sess.user.username, f"TRANSLATION_{decision.upper()}{'_REFUSED' if err else ''}", f"submission:{submission_id}",
                         {"requestId": sub.request_id, "state": sub.state, "refusal": str(err) if err else None, "acknowledged": ack,
                          "reviewerEsSha256": text_sha(reviewer_text.strip()) if reviewer_text.strip() else None})
        if err is not None:
            raise DomainError(403 if "separation" in str(err) or "assigned reviewer" in str(err) or "only" in str(err) else 409, str(err))
        return self.view_for(sess, submission_id)

    def adjudicate(self, sess: Session, submission_id: str, selection: str, qualification_id: str, note: str) -> dict[str, Any]:
        need(sess, "adjudicator")
        sub, _label = self._load_submission(submission_id)
        q = self._qualification(sess.user.username, "adjudicator")
        if q is None or q["qualification_id"] != qualification_id:
            raise DomainError(403, "an active adjudicator qualification is required")
        if selection not in ("TRANSLATOR", "REVIEWER", "REJECT"):
            raise DomainError(422, "selection must be TRANSLATOR, REVIEWER or REJECT")
        now = self.s.clock()
        try:
            choice = cast(Literal["TRANSLATOR", "REVIEWER", "REJECT"], selection)
            wf.adjudicate(sub, actor_of(sess), now, selection=choice, qualification=qualification_id, note=note)
        except wf.WorkflowError as exc:
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "TRANSLATION_ADJUDICATION_REFUSED", f"submission:{submission_id}", {"refusal": str(exc)})
            raise DomainError(409, str(exc)) from exc
        with tx(self.con):
            self.con.execute("UPDATE submissions SET state=?, es_text=?, problems=?, approvals=?, rejection=?, review=?, adjudication=? WHERE submission_id=?",
                             (sub.state, sub.es_text, json.dumps([p.__dict__ for p in sub.problems]), json.dumps(sub.approvals),
                              json.dumps(sub.rejection) if sub.rejection else None, json.dumps(sub.review) if sub.review else None,
                              json.dumps(sub.adjudication), submission_id))
            if sub.request_id:
                self.con.execute("UPDATE translation_requests SET state=? WHERE request_id=?", (sub.state, sub.request_id))
            audit.record(self.con, now, sess.user.username, "TRANSLATION_ADJUDICATED", f"submission:{submission_id}",
                         {"requestId": sub.request_id, "selection": selection, "state": sub.state, "qualification": qualification_id})
        return self.view_for(sess, submission_id)

    # ------------------------------------------------------------------ official pairings
    def official_pairs(self, label_file_id: str) -> list[dict[str, Any]]:
        ex = self.extraction(label_file_id)
        done = {tuple(r.source.get("statementIds", [])) for r in self._confirmed(label_file_id)}
        return [{"pairId": p.pair_id, "alignment": p.alignment, "en": p.en_text, "es": p.es_text, "esPage": p.es_page, "problems": [x.__dict__ for x in p.problems],
                 "enIds": p.en_ids, "confirmed": tuple(p.en_ids) in done, "offerable": p.offerable} for p in find_pairs(ex)]

    def confirm_official(self, sess: Session, label_file_id: str, pair_id: str, *, ack: bool = False, note: str = "") -> dict[str, Any]:
        need(sess, "approver")
        self._require_qualification(sess, "reviewer")
        ex = self.extraction(label_file_id)
        pairs = find_pairs(ex)
        pair: OfficialPair | None = next((p for p in pairs if p.pair_id == pair_id), None)
        if pair is None:
            raise DomainError(404, "no such pairing in this label")
        base = next((r for r in records_from_pairs(ex, [pair])), None)
        if base is None:
            raise DomainError(409, "the pairing cannot be confirmed")
        now = self.s.clock()
        row = self._label_row(label_file_id)
        ref = self.snaps.latest("label-pdf", label_file_id)
        if ref is None:
            raise DomainError(500, "the preserved official source document is missing")
        source_url = row["source_url"]
        if not source_url and not bool(row["synthetic"]):
            raise DomainError(409, "an official source URL is required before confirming a product-specific Spanish association")
        document = OfficialDocument(row["product_id"], label_file_id, row["accepted_date"] or "unknown",
                                    source_url or "synthetic://uploaded-label", ref.sha256, ref.bytes,
                                    "EXTRACTED" if ex.complete else "PARTIAL_TEXT_LAYER", "pdfplumber+human-association")
        try:
            rec = confirm(base, pair, wf.Actor(sess.user.username, frozenset(sess.user.roles)), now, document=document,
                          current_label_sha256=ex.sha256, ack_warnings=ack, note=note)
        except wf.WorkflowError as exc:
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "OFFICIAL_CONFIRM_REFUSED", f"pair:{pair_id}", {"refusal": str(exc)})
            raise DomainError(409, str(exc)) from exc
        with tx(self.con):
            self.con.execute("INSERT INTO official_confirmations(label_file_id, pair_id, record_json, confirmed_by, confirmed_at) VALUES (?,?,?,?,?)",
                             (label_file_id, pair_id, canonical_json(_record_to_json(rec)), sess.user.username, now))
            audit.record(self.con, now, sess.user.username, "OFFICIAL_PAIRING_CONFIRMED", f"pair:{pair_id}", {"labelFileId": label_file_id, "esSha256": rec.es_sha256})
        return {"pairId": pair_id, "status": rec.status}

    # ------------------------------------------------------------------ guide verification
    def guide_verify(self, sess: Session, entry_id: str, status: str, review_role: str, *, seen_en: str, seen_es: str,
                     pairing_override: bool = False, note: str = "") -> dict[str, Any]:
        need(sess, "guide_reviewer")
        now = self.s.clock()
        decision = {"entryId": entry_id, "status": status, "verifiedBy": review_role, "verifiedAt": now[:10], "seenEnSha256": seen_en,
                    "seenEsSha256": seen_es, "pairingOverride": pairing_override, "note": f"{note} [recorded by {sess.user.username}]".strip()}
        try:
            n = apply_verification(self.s.guide_dir / "entries.json", [decision])
        except ValueError as exc:
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "GUIDE_VERIFY_REFUSED", f"guide:{entry_id}", {"refusal": str(exc)})
            raise DomainError(409, str(exc)) from exc
        with tx(self.con):
            self.con.execute("INSERT INTO guide_decisions(entry_id, status, actor, role, at, note) VALUES (?,?,?,?,?,?)",
                             (entry_id, status, sess.user.username, review_role, now, note))
            audit.record(self.con, now, sess.user.username, f"GUIDE_{status}", f"guide:{entry_id}", {"role": review_role, "pairingOverride": pairing_override})
        self.invalidate_extractions()
        return {"entryId": entry_id, "status": status, "counts": n}

    # ------------------------------------------------------------------ accepted official-source candidates (restricted reviewer data)
    def import_source_candidates(self, sess: Session, path: Path) -> dict[str, Any]:
        need(sess, "admin")
        if not path.is_file():
            raise DomainError(404, "the accepted source-candidate file is not available on this server")
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise DomainError(422, "source-candidate import is not readable JSON") from exc
        if not isinstance(doc, dict) or doc.get("schemaVersion") != "1.0.0" or not isinstance(doc.get("documents"), list) or not isinstance(doc.get("candidates"), list):
            raise DomainError(422, "source-candidate import has an invalid shape")
        expected = doc.get("integritySha256")
        actual = sha256_text(portable_canonical({k: v for k, v in doc.items() if k != "integritySha256"}))
        if expected != actual:
            raise DomainError(422, "source-candidate import failed its integrity hash")
        if len(doc["candidates"]) != 35 or any(c.get("status") != "HUMAN_REVIEW_REQUIRED" or c.get("workerDisplayEligible") is not False for c in doc["candidates"]):
            raise DomainError(422, "accepted Paraquat import must contain 35 pending, non-displayable associations")
        now = self.s.clock()
        with tx(self.con):
            for source in doc["documents"]:
                page_range = source.get("pageRange") or []
                self.con.execute("INSERT OR REPLACE INTO source_documents(document_id,product_id,label_file_id,kind,document_date,approval_notation_date,page_start,page_end,source_url,sha256,bytes,provenance_note,imported_at) "
                                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (source["documentId"], source["productId"], source["labelFileId"], source["kind"], source["documentDate"],
                                  source.get("approvalNotationDate"), page_range[0], page_range[1], source["sourceUrl"], source["sha256"], source["bytes"],
                                  source["provenanceNote"], now))
            for candidate in doc["candidates"]:
                self.con.execute("INSERT OR IGNORE INTO source_candidates(pair_id,product_id,label_file_id,source_document_id,page,table_no,row_no,section_id,en_text,es_text,en_sha256,es_sha256,unmapped_glyphs,proposed_by,status,worker_display_eligible,imported_at) "
                                 "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (candidate["pairId"], candidate["productId"], candidate["labelFileId"], candidate["sourceDocumentId"], candidate["page"],
                                  candidate["table"], candidate["row"], candidate["section"], candidate["enTextVerbatim"], candidate["esTextVerbatim"],
                                  candidate["enSha256"], candidate["esSha256"], int(candidate["unmappedGlyphs"]), candidate["proposedBy"],
                                  "HUMAN_REVIEW_REQUIRED", 0, now))
            audit.record(self.con, now, sess.user.username, "SOURCE_CANDIDATES_IMPORTED", f"dataset:{doc.get('datasetId')}",
                         {"path": str(path), "integritySha256": actual, "candidates": len(doc["candidates"]), "workerDisplayEligible": 0})
        return {"datasetId": doc.get("datasetId"), "candidates": len(doc["candidates"]), "status": "HUMAN_REVIEW_REQUIRED", "integritySha256": actual}

    def source_candidates(self, sess: Session, label_file_id: str) -> dict[str, Any]:
        need(sess, "approver", "adjudicator", "auditor")
        documents = [{k: row[k] for k in row.keys()} for row in self.con.execute("SELECT * FROM source_documents WHERE label_file_id=? ORDER BY page_start", (label_file_id,))]
        candidates = []
        for row in self.con.execute("SELECT * FROM source_candidates WHERE label_file_id=? ORDER BY page, table_no, row_no", (label_file_id,)):
            candidates.append({"pairId": row["pair_id"], "productId": row["product_id"], "labelFileId": row["label_file_id"],
                               "sourceDocumentId": row["source_document_id"], "page": row["page"], "table": row["table_no"], "row": row["row_no"],
                               "section": row["section_id"], "enTextVerbatim": row["en_text"], "esTextVerbatim": row["es_text"],
                               "enSha256": row["en_sha256"], "esSha256": row["es_sha256"], "unmappedGlyphs": bool(row["unmapped_glyphs"]),
                               "status": row["status"], "firstReview": json.loads(row["first_review"]) if row["first_review"] else None,
                               "independentReview": json.loads(row["independent_review"]) if row["independent_review"] else None,
                               "disagreement": json.loads(row["disagreement"]) if row["disagreement"] else None,
                               "adjudication": json.loads(row["adjudication"]) if row["adjudication"] else None,
                               "workerDisplayEligible": bool(row["worker_display_eligible"])})
        return {"labelFileId": label_file_id, "documents": documents, "candidates": candidates,
                "pending": sum(c["status"] == "HUMAN_REVIEW_REQUIRED" for c in candidates)}

    def review_source_candidate(self, sess: Session, pair_id: str, decision: str, qualification_id: str, note: str) -> dict[str, Any]:
        need(sess, "approver")
        if decision not in ("APPROVE", "REJECT", "DISCUSS") or not note.strip():
            raise DomainError(422, "decision and a written note are required")
        qualification = self._qualification(sess.user.username, "reviewer")
        if qualification is None or qualification["qualification_id"] != qualification_id:
            raise DomainError(403, "an active reviewer qualification is required")
        row = self.con.execute("SELECT * FROM source_candidates WHERE pair_id=?", (pair_id,)).fetchone()
        if row is None:
            raise DomainError(404, "no such source candidate")
        # Recorded reviews are immutable: once both reviews exist (or the pair is adjudicated) no later review may overwrite them.
        if row["independent_review"] or row["status"] not in ("HUMAN_REVIEW_REQUIRED", "INDEPENDENT_REVIEW_REQUIRED"):
            raise DomainError(409, f"this association is {row['status']}; recorded reviews cannot be replaced")
        now = self.s.clock()
        review = {"actor": sess.user.username, "qualification": qualification_id, "decision": decision, "note": note.strip(), "at": now,
                  "seenEnSha256": row["en_sha256"], "seenEsSha256": row["es_sha256"]}
        first = json.loads(row["first_review"]) if row["first_review"] else None
        with tx(self.con):
            if first is None:
                self.con.execute("UPDATE source_candidates SET first_review=?, status='INDEPENDENT_REVIEW_REQUIRED' WHERE pair_id=?",
                                 (json.dumps(review), pair_id))
                status = "INDEPENDENT_REVIEW_REQUIRED"
            else:
                if first["actor"].casefold() == sess.user.username.casefold():
                    raise DomainError(409, "the independent reviewer must be a different person")
                disagreement = None
                if first["decision"] == decision == "APPROVE":
                    status = "INDEPENDENT_REVIEW_COMPLETE"  # still needs a distinct adjudicator before display
                elif first["decision"] == decision == "REJECT":
                    status = "REJECTED"  # two independent rejections; nothing to adjudicate
                else:
                    status = "DISAGREEMENT"
                if status == "DISAGREEMENT":
                    disagreement = {"firstDecision": first["decision"], "secondDecision": decision, "recordedAt": now}
                self.con.execute("UPDATE source_candidates SET independent_review=?, disagreement=?, status=? WHERE pair_id=?",
                                 (json.dumps(review), json.dumps(disagreement) if disagreement else None, status, pair_id))
            audit.record(self.con, now, sess.user.username, "SOURCE_CANDIDATE_REVIEWED", f"pair:{pair_id}",
                         {"decision": decision, "qualification": qualification_id, "resultingStatus": status})
        return {"pairId": pair_id, "status": status, "workerDisplayEligible": False}

    def adjudicate_source_candidate(self, sess: Session, pair_id: str, decision: str, qualification_id: str, note: str) -> dict[str, Any]:
        need(sess, "adjudicator")
        if decision not in ("APPROVE", "REJECT") or not note.strip():
            raise DomainError(422, "adjudication decision and note are required")
        qualification = self._qualification(sess.user.username, "adjudicator")
        if qualification is None or qualification["qualification_id"] != qualification_id:
            raise DomainError(403, "an active adjudicator qualification is required")
        row = self.con.execute("SELECT * FROM source_candidates WHERE pair_id=?", (pair_id,)).fetchone()
        if row is None:
            raise DomainError(404, "no such source candidate")
        first = json.loads(row["first_review"]) if row["first_review"] else None
        second = json.loads(row["independent_review"]) if row["independent_review"] else None
        if first is None or second is None:
            raise DomainError(409, "two independent reviews are required before adjudication")
        # Adjudication is open only after two reviews and only once; a recorded adjudication or a unanimous rejection is final.
        if row["status"] not in ("INDEPENDENT_REVIEW_COMPLETE", "DISAGREEMENT"):
            raise DomainError(409, f"adjudication is not open for a {row['status']} association")
        if sess.user.username.casefold() in {first["actor"].casefold(), second["actor"].casefold()}:
            raise DomainError(409, "the adjudicator must be distinct from both reviewers")
        now = self.s.clock()
        adjudication = {"actor": sess.user.username, "qualification": qualification_id, "decision": decision, "note": note.strip(), "at": now}
        status = "APPROVED_ASSOCIATION" if decision == "APPROVE" else "REJECTED"
        eligible = int(decision == "APPROVE")
        with tx(self.con):
            self.con.execute("UPDATE source_candidates SET adjudication=?, status=?, worker_display_eligible=? WHERE pair_id=?",
                             (json.dumps(adjudication), status, eligible, pair_id))
            audit.record(self.con, now, sess.user.username, "SOURCE_CANDIDATE_ADJUDICATED", f"pair:{pair_id}",
                         {"decision": decision, "qualification": qualification_id, "resultingStatus": status})
        return {"pairId": pair_id, "status": status, "workerDisplayEligible": bool(eligible)}

    # ------------------------------------------------------------------ packages
    def _g1_gate_record(self) -> dict[str, Any]:
        if self.s.g1_results is None or not Path(self.s.g1_results).exists():
            return {"guideMatching": {"decision": "INCOMPLETE", "resultSha256": None, "runId": None}}
        raw = Path(self.s.g1_results).read_bytes()
        doc = json.loads(raw)
        return {"guideMatching": {"decision": doc.get("decision", "INCOMPLETE"), "resultSha256": sha256_bytes(raw),
                                  "runId": doc.get("runId"), "corpusManifestSha256": doc.get("corpusManifestSha256")}}

    def build(self, sess: Session, label_file_id: str) -> dict[str, Any]:
        need(sess, "publisher")
        row = self._label_row(label_file_id)
        ex = self.extraction(label_file_id)
        entries = self.guide_entries()
        now = self.s.clock()
        gates = self._g1_gate_record()
        guide_gate = gates["guideMatching"]
        source_ref = self.snaps.latest("label-pdf", label_file_id)
        if source_ref is None:
            raise DomainError(500, "the preserved source PDF is missing")
        try:
            pkg = build_label_package(
                ex, entries, product={"productId": row["product_id"], "name": row["product_name"], "registrant": row["registrant"], "aliases": json.loads(row["aliases"])},
                url=row["source_url"] or "https://example.invalid/unknown", accepted_date=row["accepted_date"], versions=json.loads(row["versions"]),
                document_path=f"labels/{label_file_id}.pdf", document_bytes=source_ref.bytes, built_at=now,
                guide={"edition": "STGPL-2e-2024-12", "verifiedEntries": sum(1 for e in entries if (e.get("verification") or {}).get("status") == "VERIFIED")},
                capability_gates=gates, submissions=self._live_submissions(label_file_id, ex), confirmed_official=self._confirmed(label_file_id),
                synthetic=bool(row["synthetic"]), current_g1_decision=guide_gate["decision"], current_g1_sha256=guide_gate["resultSha256"])
        except ValueError as exc:
            with tx(self.con):
                audit.record(self.con, now, sess.user.username, "PACKAGE_BUILD_REJECTED", f"label:{label_file_id}", {"problems": str(exc)[:2000]})
            raise DomainError(422, "the package did not pass validation", {"problems": str(exc).splitlines()[1:]}) from exc
        h = pkg["contentHash"]
        with tx(self.con):
            self.con.execute("INSERT OR IGNORE INTO packages(content_hash,label_file_id,built_by,built_at,state,body) VALUES (?,?,?,?,?,?)",
                             (h, label_file_id, sess.user.username, now, "BUILT", canonical_json(pkg)))
            audit.record(self.con, now, sess.user.username, "PACKAGE_BUILT", f"package:{h}", {"labelFileId": label_file_id, "coverage": _cov_counts(pkg)})
        return {"contentHash": h, "coverage": pkg["coverage"], "synthetic": pkg["synthetic"], "complete": pkg["label"]["complete"]}

    def publish(self, sess: Session, content_hash: str) -> dict[str, Any]:
        need(sess, "publisher")
        r = self.con.execute("SELECT * FROM packages WHERE content_hash = ?", (content_hash,)).fetchone()
        if r is None:
            raise DomainError(404, "no such package")
        pkg = json.loads(r["body"])
        gates = self._g1_gate_record()
        guide_gate = gates["guideMatching"]
        problems = validate_package(pkg, self.guide_entries(), current_g1_decision=guide_gate["decision"],
                                    current_g1_sha256=guide_gate["resultSha256"])  # guide state/gate may have changed since build
        if problems:
            raise DomainError(422, "the package no longer passes validation", {"problems": [str(p) for p in problems]})
        now = self.s.clock()
        ref = self.snaps.latest("label-pdf", r["label_file_id"])
        if ref is None:
            raise DomainError(500, "the preserved source document is missing")
        source_pdf = self.snaps.get(ref)
        if sha256_bytes(source_pdf) != pkg["label"]["documentSha256"]:
            raise DomainError(500, "the preserved source document failed the package binding check")
        out_dir = self.s.published_dir / "packages" / r["label_file_id"]
        label_dir = self.s.published_dir / "labels"
        out_dir.mkdir(parents=True, exist_ok=True)
        label_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / f"{content_hash}.json").write_text(pretty_json(pkg), encoding="utf-8")
        (label_dir / f"{r['label_file_id']}.pdf").write_bytes(source_pdf)
        with tx(self.con):
            self.con.execute("UPDATE packages SET state = 'SUPERSEDED' WHERE label_file_id = ? AND state = 'PUBLISHED'", (r["label_file_id"],))
            self.con.execute("UPDATE packages SET state = 'PUBLISHED', published_by = ?, published_at = ? WHERE content_hash = ?", (sess.user.username, now, content_hash))
            audit.record(self.con, now, sess.user.username, "PACKAGE_PUBLISHED", f"package:{content_hash}", {"labelFileId": r["label_file_id"], "synthetic": pkg["synthetic"]})
        self.write_index()
        return {"contentHash": content_hash, "state": "PUBLISHED", "path": f"packages/{r['label_file_id']}/{content_hash}.json"}

    def write_index(self) -> dict[str, Any]:
        products: dict[str, dict[str, Any]] = {}
        for r in self.con.execute("SELECT p.content_hash, p.label_file_id, p.published_at, p.body, l.product_id, l.product_name, l.registrant, l.aliases, l.accepted_date, l.synthetic "
                                  "FROM packages p JOIN labels l ON l.label_file_id = p.label_file_id WHERE p.state = 'PUBLISHED' ORDER BY l.product_id, l.accepted_date DESC"):
            pkg = json.loads(r["body"])
            prod = products.setdefault(r["product_id"], {"productId": r["product_id"], "name": r["product_name"], "registrant": r["registrant"],
                                                         "aliases": json.loads(r["aliases"]), "labels": []})
            prod["aliases"] = sorted(set(prod["aliases"]) | set(json.loads(r["aliases"])))
            body_bytes = len(pretty_json(pkg).encode("utf-8"))
            prod["labels"].append({"labelFileId": r["label_file_id"], "acceptedDate": r["accepted_date"], "contentHash": r["content_hash"],
                                   "path": f"packages/{r['label_file_id']}/{r['content_hash']}.json", "bytes": body_bytes,
                                   "documentPath": pkg["label"]["documentPath"], "documentSha256": pkg["label"]["documentSha256"],
                                   "documentBytes": pkg["label"]["documentBytes"], "synthetic": bool(r["synthetic"]), "complete": pkg["label"]["complete"],
                                   "coverage": pkg["coverage"], "publishedAt": r["published_at"]})
        idx = {"schemaVersion": "1.0.0", "generatedAt": self.s.clock(), "synthetic": any(l["synthetic"] for p in products.values() for l in p["labels"]),
               "products": sorted(products.values(), key=lambda p: p["productId"])}
        idx["indexHash"] = sha256_bytes(portable_canonical({k: v for k, v in idx.items() if k not in ("indexHash", "generatedAt")}).encode())
        self.s.published_dir.mkdir(parents=True, exist_ok=True)
        (self.s.published_dir / "index.json").write_text(pretty_json(idx), encoding="utf-8")
        return idx

    def list_packages(self) -> list[dict[str, Any]]:
        return [{"contentHash": r["content_hash"], "labelFileId": r["label_file_id"], "state": r["state"], "builtBy": r["built_by"], "builtAt": r["built_at"],
                 "publishedBy": r["published_by"], "publishedAt": r["published_at"]} for r in self.con.execute("SELECT * FROM packages ORDER BY built_at DESC")]

    # ------------------------------------------------------------------ dashboard
    def dashboard(self) -> dict[str, Any]:
        labels = self.list_labels()
        per_label: list[dict[str, Any]] = []
        tot: dict[str, int] = dict.fromkeys(ALL_STATUSES, 0)
        for l in labels:
            _, recs = self.records(l["labelFileId"])
            c = dict.fromkeys(ALL_STATUSES, 0)
            for r in recs:
                c[r.status] += 1
                tot[r.status] += 1
            per_label.append({"labelFileId": l["labelFileId"], "productName": l["productName"], "synthetic": l["synthetic"], "statusCounts": c})
        queue = {st: self.con.execute("SELECT COUNT(*) AS n FROM submissions WHERE state = ?", (st,)).fetchone()["n"] for st in STATE_ORDER}
        g1: dict[str, Any] | None = None
        if self.s.g1_results and Path(self.s.g1_results).exists():
            g1 = json.loads(Path(self.s.g1_results).read_text(encoding="utf-8"))
        entries = self.guide_entries()
        gc: dict[str, int] = {}
        for e in entries:
            st = (e.get("verification") or {}).get("status", "NEEDS_MANUAL")
            gc[st] = gc.get(st, 0) + 1
        return {"labels": per_label, "statusTotals": tot, "submissionQueue": queue, "guideEntries": {"total": len(entries), "byStatus": gc},
                "g1": _g1_summary(g1), "auditChainProblems": audit.verify(self.con), "note": "Counts per status and per source. They are never combined into one coverage figure."}


def _product_view(product: Any) -> dict[str, Any]:
    return {"queryRegNo": product.query_reg_no, "productId": product.product_id, "productName": product.product_name,
            "status": product.product_status, "statusDate": product.product_status_date, "registrant": product.registrant,
            "signalWord": product.signal_word, "restrictedUse": product.rup, "formulations": product.formulations,
            "sites": product.sites, "activeIngredients": product.active_ingredients, "transfers": product.transfers,
            "labels": [{"labelFileId": label.label_file_id, "pdffile": label.pdffile, "labelRegNo": label.label_reg_no,
                        "acceptedDate": label.accepted_date} for label in sorted(product.label_files, key=lambda item: (item.accepted_date, item.label_file_id), reverse=True)]}


def _g1_summary(g1: dict[str, Any] | None) -> dict[str, Any]:
    if g1 is None:
        return {"available": False}
    metrics = g1.get("metrics") or {}
    pending = [k for k, v in metrics.items() if v is None]
    return {"available": True, "gateStatus": g1.get("decision") or g1.get("status") or "UNKNOWN", "annotationComplete": bool(g1.get("annotationComplete")),
            "humanDependentMetrics": f"{len(pending)} metric(s) are null because human annotation is incomplete" if pending else "all present"}


def _cov_counts(pkg: dict[str, Any]) -> dict[str, int]:
    return {k: v["count"] for k, v in pkg["coverage"].items() if isinstance(v, dict)}


def _to_submission(r: sqlite3.Row) -> wf.Submission:
    review = json.loads(r["review"]) if "review" in r.keys() and r["review"] else None
    adjudication = json.loads(r["adjudication"]) if "adjudication" in r.keys() and r["adjudication"] else None
    return wf.Submission(
        r["submission_id"], r["statement_id"], r["label_file_id"], r["label_sha256"], r["en_text"], r["es_text"], r["author"], r["created_at"],
        r["state"], [wf.Problem(**p) for p in json.loads(r["problems"])], json.loads(r["approvals"]),
        json.loads(r["rejection"]) if r["rejection"] else None,
        r["request_id"] if "request_id" in r.keys() else None, r["assigned_reviewer"] if "assigned_reviewer" in r.keys() else None,
        r["translator_qualification"] if "translator_qualification" in r.keys() else None,
        r["reviewer_qualification"] if "reviewer_qualification" in r.keys() else None, review, adjudication,
    )


def _record_to_json(r: TranslationRecord) -> dict[str, Any]:
    p = r.provenance
    return {"statementId": r.statement_id, "sectionId": r.section_id, "route": r.route, "en": r.en_text, "status": r.status, "es": r.es_text, "source": r.source,
            "approvals": r.approvals, "synthetic": r.synthetic, "covers": r.covers, "reasons": r.reasons,
            "prov": {"labelFileId": p.label_file_id, "labelSha256": p.label_sha256, "statementId": p.statement_id, "page": p.page, "bbox": list(p.bbox),
                     "lines": [[a, b, list(c)] for a, b, c in p.lines]}}


def _record_from_json(d: dict[str, Any]) -> TranslationRecord:
    p = d["prov"]
    prov = Provenance(p["labelFileId"], p["labelSha256"], p["statementId"], p["page"], tuple(p["bbox"]), tuple((a, b, tuple(c)) for a, b, c in p["lines"]))
    try:
        return TranslationRecord(d["statementId"], d["sectionId"], d["route"], d["en"], d["status"], prov, d["es"], d["source"], d["reasons"], None, d["approvals"], d["synthetic"], d["covers"])
    except RecordInvariantError as exc:
        raise DomainError(500, "a stored confirmation violates the record invariants") from exc
