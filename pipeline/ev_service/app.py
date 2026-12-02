"""FastAPI review service (internal). Not used by workers: the worker app is static and offline-first and reads published files only.

Security posture: HttpOnly SameSite=Strict session cookie; CSRF header on every unsafe request; Origin check; strict CSP and other
headers on every response; request-size limits; generic error bodies (no stack traces); role checks in the domain layer.
"""

from __future__ import annotations

import csv
import io
import json
import logging
import math
import re
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from ev_pipeline.snapshot.store import SnapshotStore
from ev_service import audit, security
from ev_service.config import Settings
from ev_service.db import connect, migrate
from ev_service.domain import DomainError, Review, need, need_read
from ev_service.security import AuthError, Session

log = logging.getLogger("ev_service")
COOKIE = "ev_session"
CONSOLE_DIR = Path(__file__).parent / "console"
ID_RE = r"^[A-Za-z0-9][A-Za-z0-9._:\-]{0,119}$"
SAFE_ID = re.compile(ID_RE)
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
HEADERS = {
    "Content-Security-Policy": CSP, "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()", "Cross-Origin-Opener-Policy": "same-origin", "Cross-Origin-Resource-Policy": "same-origin",
}


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserBody(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)
    roles: list[str] = Field(min_length=1, max_length=8)


class UserPatch(BaseModel):
    active: bool | None = None
    roles: list[str] | None = Field(default=None, max_length=8)


class EpaIngestBody(BaseModel):
    queryRegNo: str = Field(pattern=r"^\d{1,6}-\d{1,5}(-\d{1,6})?$")
    productId: str = Field(pattern=r"^\d{1,6}-\d{1,5}(-\d{1,6})?$")
    labelFileId: str = Field(pattern=r"^\d{6}-\d{5}-\d{8}$")


class QualificationBody(BaseModel):
    userId: int = Field(gt=0)
    kind: str = Field(pattern="^(translator|reviewer|adjudicator)$")
    credentialReference: str = Field(min_length=1, max_length=500)


class TranslationRequestBody(BaseModel):
    labelFileId: str = Field(pattern=ID_RE)
    statementId: str = Field(max_length=200)
    translator: str = Field(min_length=1, max_length=64)
    reviewer: str = Field(min_length=1, max_length=64)


class SubmitBody(BaseModel):
    requestId: str = Field(pattern=ID_RE)
    esText: str = Field(min_length=1, max_length=4000)


class DecideBody(BaseModel):
    decision: str = Field(pattern="^(approve|reject|disagree)$")
    acknowledgeWarnings: bool = False
    note: str = Field(default="", max_length=2000)
    reason: str = Field(default="", max_length=2000)
    reviewerText: str = Field(default="", max_length=4000)


class AdjudicateBody(BaseModel):
    selection: str = Field(pattern="^(TRANSLATOR|REVIEWER|REJECT)$")
    qualificationId: str = Field(pattern=ID_RE)
    note: str = Field(min_length=1, max_length=2000)


class ConfirmBody(BaseModel):
    acknowledgeWarnings: bool = False
    note: str = Field(default="", max_length=2000)


class SourceReviewBody(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT|DISCUSS)$")
    qualificationId: str = Field(pattern=ID_RE)
    note: str = Field(min_length=1, max_length=2000)


class SourceAdjudicateBody(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT)$")
    qualificationId: str = Field(pattern=ID_RE)
    note: str = Field(min_length=1, max_length=2000)


class GuideVerifyBody(BaseModel):
    entryId: str = Field(pattern=ID_RE)
    status: str = Field(pattern="^(VERIFIED|REJECTED)$")
    reviewRole: str = Field(pattern="^(ES-reviewer|SAF-reviewer)$")
    seenEnSha256: str = Field(pattern="^[0-9a-f]{64}$")
    seenEsSha256: str = Field(pattern="^[0-9a-f]{64}$")
    pairingOverride: bool = False
    note: str = Field(default="", max_length=2000)


def session(request: Request) -> Session:
    """Authenticated session for this request. Module-level so FastAPI can resolve the `S` alias under postponed annotations."""
    st: Settings = request.app.state.settings
    sess = security.session_from_token(request.app.state.con, st, request.cookies.get(COOKIE))
    if sess is None:
        raise AuthError(401, "authentication required")
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.headers.get("x-csrf-token") != sess.csrf:
        raise AuthError(403, "missing or invalid CSRF token")
    return sess


S = Annotated[Session, Depends(session)]


def create_app(settings: Settings) -> FastAPI:
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = connect(settings.db_path)
    migrate(con, settings.clock)
    snaps = SnapshotStore(settings.snapshot_dir)
    review = Review(con, settings, snaps)
    app = FastAPI(title="Etiqueta Viva review service", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.settings, app.state.con, app.state.review = settings, con, review
    attempts: dict[str, deque[float]] = defaultdict(deque)

    # ------------------------------------------------------------------ middleware
    @app.middleware("http")
    async def guard(request: Request, call_next: Any) -> Response:
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            allowed = {f"{request.url.scheme}://{request.headers.get('host', '')}", *settings.allowed_origins}
            if origin is not None and origin not in allowed:
                return _json(403, {"error": "cross-origin request refused"})
        resp: Response
        try:
            resp = await call_next(request)
        except Exception:  # never leak internals
            log.exception("unhandled error on %s %s", request.method, request.url.path)
            resp = _json(500, {"error": "internal error"})
        for k, v in HEADERS.items():
            resp.headers[k] = v
        if request.url.path.startswith("/api"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        return _json(exc.status, {"error": exc.message, **exc.extra})

    @app.exception_handler(AuthError)
    async def _auth(_: Request, exc: AuthError) -> JSONResponse:
        return _json(exc.status, {"error": exc.message})

    # ------------------------------------------------------------------ auth
    @app.post("/api/login")
    async def login(body: LoginBody, request: Request, response: Response) -> dict[str, Any]:
        ip = request.client.host if request.client else "?"
        q = attempts[ip]
        now = time.monotonic()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= 20:
            raise AuthError(429, "too many login attempts; wait a minute")
        q.append(now)
        token, sess = security.login(con, settings, body.username, body.password)
        response.set_cookie(COOKIE, token, httponly=True, secure=settings.secure_cookies, samesite="strict", max_age=settings.session_ttl_s, path="/")
        return {"username": sess.user.username, "roles": sorted(sess.user.roles), "csrf": sess.csrf}

    @app.post("/api/logout")
    async def logout(request: Request, response: Response, sess: S) -> dict[str, str]:
        security.logout(con, settings, request.cookies.get(COOKIE, ""), sess)
        response.delete_cookie(COOKIE, path="/")
        return {"status": "ok"}

    @app.get("/api/me")
    async def me(sess: S) -> dict[str, Any]:
        return {"username": sess.user.username, "roles": sorted(sess.user.roles), "csrf": sess.csrf}

    # ------------------------------------------------------------------ users (admin)
    @app.get("/api/users")
    async def users(sess: S) -> list[dict[str, Any]]:
        need(sess, "admin")
        return [{"id": r["id"], "username": r["username"], "roles": json.loads(r["roles"]), "active": bool(r["active"]), "createdAt": r["created_at"]}
                for r in con.execute("SELECT * FROM users ORDER BY username")]

    @app.post("/api/users", status_code=201)
    async def add_user(body: UserBody, sess: S) -> dict[str, Any]:
        need(sess, "admin")
        u = security.create_user(con, settings, body.username, body.password, body.roles, sess.user.username)
        return {"id": u.id, "username": u.username, "roles": sorted(u.roles)}

    @app.patch("/api/users/{user_id}")
    async def patch_user(user_id: int, body: UserPatch, sess: S) -> dict[str, Any]:
        need(sess, "admin")
        if user_id == sess.user.id and (body.active is False or (body.roles is not None and "admin" not in body.roles)):
            raise DomainError(409, "an admin cannot remove their own admin access")
        if user_id == sess.user.id and body.roles is not None and set(body.roles) != set(sess.user.roles):
            # D-07: an administrator must not grant themselves a reviewer, approver, adjudicator, auditor or publisher role.
            raise DomainError(403, "you cannot change your own roles; another administrator must do it")
        return security.set_user_state(con, settings, sess.user.username, user_id, active=body.active, roles=body.roles)

    # ------------------------------------------------------------------ EPA operator integration
    @app.get("/api/epa/products/{reg_no}")
    async def epa_product(reg_no: str, sess: S) -> dict[str, Any]:
        return review.epa_lookup(sess, reg_no)

    @app.post("/api/epa/ingest", status_code=201)
    async def epa_ingest(body: EpaIngestBody, sess: S) -> dict[str, Any]:
        return review.epa_ingest(sess, body.queryRegNo, body.productId, body.labelFileId)

    # ------------------------------------------------------------------ labels
    @app.post("/api/labels", status_code=201)
    async def add_label(request: Request, sess: S, labelFileId: str = Query(pattern=ID_RE), productId: str = Query(pattern=ID_RE),
                        productName: str = Query(min_length=1, max_length=200), registrant: str = Query(default="", max_length=200),
                        aliases: str = Query(default="", max_length=400), sourceUrl: str = Query(default="", max_length=400),
                        acceptedDate: str | None = Query(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$"), versions: str = Query(default="", max_length=2000),
                        synthetic: bool = False) -> dict[str, Any]:
        need(sess, "admin")
        declared = request.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > settings.max_upload_bytes:
            raise DomainError(413, "the upload is too large")
        buf = bytearray()
        async for chunk in request.stream():
            buf += chunk
            if len(buf) > settings.max_upload_bytes:
                raise DomainError(413, "the upload is too large")
        al = [a for a in (x.strip() for x in aliases.split(",")) if SAFE_ID.match(a)]
        vs = [v for v in (x.strip() for x in versions.split(",")) if SAFE_ID.match(v)]
        return review.ingest_label(sess, bytes(buf), label_file_id=labelFileId, product_id=productId, product_name=productName, registrant=registrant,
                                   aliases=[productId, *al], source_url=sourceUrl, accepted_date=acceptedDate, versions=vs or [labelFileId], synthetic=synthetic)

    @app.get("/api/labels")
    async def labels(sess: S) -> list[dict[str, Any]]:
        need_read(sess, "labels")
        return review.list_labels()

    @app.get("/api/labels/{label_id}/statements")
    async def statements(label_id: str, sess: S) -> dict[str, Any]:
        need_read(sess, "statements")
        return review.statements(label_id, sess)

    @app.get("/api/labels/{label_id}/official-pairs")
    async def pairs(label_id: str, sess: S) -> list[dict[str, Any]]:
        need_read(sess, "official-pairs")
        return review.official_pairs(label_id)

    @app.post("/api/labels/{label_id}/official-pairs/{pair_id}/confirm")
    async def confirm(label_id: str, pair_id: str, body: ConfirmBody, sess: S) -> dict[str, Any]:
        return review.confirm_official(sess, label_id, pair_id, ack=body.acknowledgeWarnings, note=body.note)

    @app.get("/api/labels/{label_id}/pages/{page}.png")
    async def page_png(label_id: str, page: int, sess: S, bbox: str = Query(default="", max_length=80)) -> Response:
        review.check_page_access(sess, label_id)
        return Response(_render(review, label_id, page, bbox), media_type="image/png")

    # ------------------------------------------------------------------ translation qualifications, assignments and review
    @app.post("/api/qualifications", status_code=201)
    async def qualification(body: QualificationBody, sess: S) -> dict[str, Any]:
        return review.add_qualification(sess, body.userId, body.kind, body.credentialReference)

    @app.post("/api/translation-requests", status_code=201)
    async def translation_request(body: TranslationRequestBody, sess: S) -> dict[str, Any]:
        return review.create_translation_request(sess, body.labelFileId, body.statementId, body.translator, body.reviewer)

    @app.post("/api/submissions", status_code=201)
    async def submit(body: SubmitBody, sess: S) -> dict[str, Any]:
        return review.submit(sess, body.requestId, body.esText)

    @app.get("/api/submissions")
    async def submissions(sess: S, state: str | None = Query(default=None, pattern="^(SUBMITTED|APPROVED|REJECTED|DISAGREEMENT|STALE|SUPERSEDED)$")) -> list[dict[str, Any]]:
        return review.visible_submissions(sess, state)

    @app.post("/api/submissions/{submission_id}/decision")
    async def decide(submission_id: str, body: DecideBody, sess: S) -> dict[str, Any]:
        return review.decide(sess, submission_id, body.decision, ack=body.acknowledgeWarnings, note=body.note, reason=body.reason,
                             reviewer_text=body.reviewerText)

    @app.post("/api/submissions/{submission_id}/adjudicate")
    async def adjudicate(submission_id: str, body: AdjudicateBody, sess: S) -> dict[str, Any]:
        return review.adjudicate(sess, submission_id, body.selection, body.qualificationId, body.note)

    # ------------------------------------------------------------------ guide
    @app.get("/api/guide/entries")
    async def guide_entries(sess: S, status: str = Query(default="NEEDS_MANUAL", pattern="^(NEEDS_MANUAL|VERIFIED|REJECTED|ALL)$"),
                            offset: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=200)) -> dict[str, Any]:
        need_read(sess, "guide-entries")
        es = review.guide_entries()
        sel = [e for e in es if status == "ALL" or (e.get("verification") or {}).get("status", "NEEDS_MANUAL") == status]
        return {"total": len(sel), "entries": sel[offset: offset + limit]}

    @app.post("/api/guide/verify")
    async def guide_verify(body: GuideVerifyBody, sess: S) -> dict[str, Any]:
        return review.guide_verify(sess, body.entryId, body.status, body.reviewRole, seen_en=body.seenEnSha256, seen_es=body.seenEsSha256,
                                   pairing_override=body.pairingOverride, note=body.note)

    # ------------------------------------------------------------------ accepted official-source reviewer packet
    @app.post("/api/source-candidates/import-accepted", status_code=201)
    async def import_accepted(sess: S) -> dict[str, Any]:
        return review.import_source_candidates(sess, settings.accepted_candidates_path)

    @app.get("/api/source-candidates/{label_id}")
    async def source_candidates(label_id: str, sess: S) -> dict[str, Any]:
        return review.source_candidates(sess, label_id)

    @app.post("/api/source-candidates/{pair_id}/review")
    async def review_source(pair_id: str, body: SourceReviewBody, sess: S) -> dict[str, Any]:
        return review.review_source_candidate(sess, pair_id, body.decision, body.qualificationId, body.note)

    @app.post("/api/source-candidates/{pair_id}/adjudicate")
    async def adjudicate_source(pair_id: str, body: SourceAdjudicateBody, sess: S) -> dict[str, Any]:
        return review.adjudicate_source_candidate(sess, pair_id, body.decision, body.qualificationId, body.note)

    def _evidence(label_id: str) -> tuple[Path, dict[str, Any]]:
        import json as _json

        from ev_pipeline.util import portable_canonical, sha256_text

        if not re.fullmatch(r"\d{6}-\d{5}-\d{8}", label_id):
            raise DomainError(404, "no evidence for this label")
        base = settings.source_evidence_dir / label_id
        if not (base / "evidence.json").is_file():
            raise DomainError(404, "no evidence for this label")
        manifest = _json.loads((base / "evidence.json").read_text(encoding="utf-8"))
        if manifest.get("manifestSha256") != sha256_text(portable_canonical({k: v for k, v in manifest.items() if k != "manifestSha256"})):
            raise DomainError(409, "evidence manifest failed its integrity check")
        return base, manifest

    def _evidence_file(base: Path, record: dict[str, Any] | None) -> FileResponse:
        import hashlib as _hashlib

        if record is None:
            raise DomainError(404, "no such evidence image")
        path = base / str(record["path"])
        if not path.is_file() or _hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
            raise DomainError(409, "evidence image failed its integrity check")
        return FileResponse(path, media_type="image/png")

    @app.get("/api/source-candidates/{label_id}/evidence")
    async def source_evidence(label_id: str, sess: S) -> dict[str, Any]:
        need(sess, "approver", "adjudicator", "auditor")
        return _evidence(label_id)[1]

    @app.get("/api/source-candidates/{label_id}/evidence/{pair_id}/{lang}.png")
    async def source_evidence_crop(label_id: str, pair_id: str, lang: str, sess: S) -> FileResponse:
        need(sess, "approver", "adjudicator", "auditor")
        base, manifest = _evidence(label_id)
        side = {"en": "english", "es": "spanish"}.get(lang)
        occurrence = next((o for o in manifest["occurrences"] if o["pairId"] == pair_id), None)
        return _evidence_file(base, occurrence[side]["crop"] if occurrence is not None and side is not None else None)

    @app.get("/api/source-candidates/{label_id}/evidence-pages/{page}.png")
    async def source_evidence_page(label_id: str, page: int, sess: S) -> FileResponse:
        need(sess, "approver", "adjudicator", "auditor")
        base, manifest = _evidence(label_id)
        return _evidence_file(base, next((p for p in manifest["pages"] if p["pageNumber"] == page), None))

    @app.get("/api/source-candidates/087290-00035-20220824/pages/{page}.png")
    async def source_page(page: int, sess: S) -> FileResponse:
        need(sess, "approver", "adjudicator", "auditor")
        if page not in (3, 4, 41, 42, 43, 44, 45, 46, 47, 48, 49):
            raise DomainError(404, "page image not in the accepted review packet")
        path = Path(__file__).resolve().parents[2] / "reports" / "release" / "source-candidates" / "087290-00035-20220824" / "pages" / f"page-{page:02d}.png"
        return FileResponse(path, media_type="image/png")

    # ------------------------------------------------------------------ packages / dashboard / audit
    @app.post("/api/labels/{label_id}/package")
    async def build(label_id: str, sess: S) -> dict[str, Any]:
        return review.build(sess, label_id)

    @app.get("/api/packages")
    async def packages(sess: S) -> list[dict[str, Any]]:
        need_read(sess, "packages")
        return review.list_packages()

    @app.post("/api/packages/{content_hash}/publish")
    async def publish(content_hash: str, sess: S) -> dict[str, Any]:
        if not re.fullmatch(r"[0-9a-f]{64}", content_hash):
            raise DomainError(422, "not a package hash")
        return review.publish(sess, content_hash)

    @app.get("/api/dashboard")
    async def dashboard(sess: S) -> dict[str, Any]:
        need_read(sess, "dashboard")
        return review.dashboard()

    @app.get("/api/audit")
    async def audit_rows(sess: S, after: int = Query(default=0, ge=0), limit: int = Query(default=200, ge=1, le=1000)) -> dict[str, Any]:
        need(sess, "auditor")
        return {"rows": audit.rows(con, limit, after), "chainProblems": audit.verify(con)}

    @app.get("/api/audit/records/{label_id}")
    async def audit_records(label_id: str, sess: S) -> dict[str, Any]:
        """RestrictedAuditProjection (DEC-036): the complete internal record of a label. Auditor role only; `admin` does not qualify."""
        return review.audit_records(sess, label_id)

    @app.get("/api/export/audit.csv")
    async def audit_csv(sess: S) -> Response:
        need(sess, "auditor")
        out = io.StringIO()
        w = csv.writer(out)
        w.writerow(["seq", "ts", "actor", "action", "subject", "detail"])
        for r in audit.rows(con, 100000):
            w.writerow([r["seq"], r["ts"], r["actor"], r["action"], r["subject"], json.dumps(r["detail"], sort_keys=True)])
        return Response(_csv_safe(out.getvalue()), media_type="text/csv", headers={"Content-Disposition": "attachment; filename=audit.csv"})

    @app.get("/api/export/labels/{label_id}/statements.json")
    async def export_statements(label_id: str, sess: S) -> Response:
        need_read(sess, "export-statements")
        return Response(json.dumps(review.statements(label_id, sess), indent=2, sort_keys=True), media_type="application/json",
                        headers={"Content-Disposition": f"attachment; filename={label_id}-statements.json"})

    # ------------------------------------------------------------------ console and published files (static)
    @app.get("/console")
    @app.get("/console/")
    async def console_index() -> FileResponse:
        return FileResponse(CONSOLE_DIR / "index.html", media_type="text/html")

    @app.get("/console/{name}")
    async def console_file(name: str) -> FileResponse:
        if name not in ("console.js", "console.css"):
            raise DomainError(404, "not found")
        return FileResponse(CONSOLE_DIR / name)

    @app.get("/healthz")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


def _json(status: int, body: dict[str, Any]) -> JSONResponse:
    return JSONResponse(body, status_code=status)


def _csv_safe(text: str) -> str:
    """Neutralise spreadsheet formula injection in exported cells."""
    out = []
    for row in csv.reader(io.StringIO(text)):
        out.append([("'" + c) if c[:1] in ("=", "+", "-", "@", "\t", "\r") else c for c in row])
    buf = io.StringIO()
    csv.writer(buf).writerows(out)
    return buf.getvalue()


def _render(review: Review, label_id: str, page: int, bbox: str) -> bytes:
    import pypdfium2 as pdfium
    from PIL import ImageDraw

    review._label_row(label_id)  # 404 for an unknown label
    ref = review.snaps.latest("label-pdf", label_id)
    if ref is None:
        raise DomainError(404, "no stored file for this label")
    data = review.snaps.get(ref)
    doc = pdfium.PdfDocument(data)
    if not 1 <= page <= len(doc):
        raise DomainError(404, "no such page")
    scale = 1.4
    img = doc[page - 1].render(scale=scale).to_pil().convert("RGB")
    if bbox:
        try:
            x0, y0, x1, y1 = (float(v) for v in bbox.split(","))
        except ValueError as exc:
            raise DomainError(422, "bbox must be x0,y0,x1,y1") from exc
        if not all(math.isfinite(v) for v in (x0, y0, x1, y1)):
            raise DomainError(422, "bbox values must be finite numbers")
        ImageDraw.Draw(img).rectangle((x0 * scale - 2, y0 * scale - 2, x1 * scale + 2, y1 * scale + 2), outline=(220, 30, 30), width=3)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
