"""Review service end to end over HTTP: ingest -> submit -> approve -> build -> publish; guide verification; official pairings; backup.

SYNTHETIC PDFs, users and Spanish placeholders only.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
import httpx
from pdfgen import make_pdf, make_two_column_pdf
from test_label_service import LATEST, Net
from test_service_security import Api, Clock, make_user

from ev_pipeline.ppls.client import EpaSession
from ev_service import audit, cli, domain
from ev_pipeline.guide.ingest import hash_side
from ev_pipeline.translate.package import validate_package
from ev_service.app import create_app
from ev_service.config import Settings

PAGE = ["PRECAUTIONARY STATEMENTS", "Wear gloves while mixing.", "Do not enter the treated area for 12 hours.", "Keep the lid closed."]
LABEL = "SYN-000001-00001-20260101"
ES_GLOVES = "[SYNTHETIC-ES-GLOVES]"
ES12 = "SYNTHETIC no entre 12 horas"  # ev-allow-spanish: synthetic test input


def guide_entry(eid: str, en: str, es: str, *, verified: bool = False, pairing: str = "POSITIONAL_OK") -> dict[str, Any]:
    return {"entryId": eid, "section": "PRECAUTIONARY", "page": 1, "en": en, "es": es, "enSha256": hash_side(en), "esSha256": hash_side(es), "pairing": pairing,
            "pairingFlags": [] if pairing == "POSITIONAL_OK" else ["MISALIGNED"], "isTemplate": False,
            "verification": {"status": "VERIFIED", "verifiedBy": "ES-reviewer", "verifiedAt": "2026-01-01"} if verified else {"status": "NEEDS_MANUAL", "verifiedBy": None, "verifiedAt": None}}


@pytest.fixture
def env(tmp_path: Path):
    guide = tmp_path / "guide"
    guide.mkdir()
    (guide / "entries.json").write_text(json.dumps({"entries": [guide_entry("G1", "Wear gloves while mixing.", ES_GLOVES),
                                                                guide_entry("G2", "Keep the lid closed.", "[SYNTHETIC-ES-LID]", pairing="MISALIGNED")]}), encoding="utf-8")
    clock = Clock()
    s = Settings(data_dir=tmp_path / "data", guide_dir=guide, clock=clock, secure_cookies=False, argon2_time_cost=1, argon2_memory_kib=8 * 1024, max_upload_bytes=300_000)
    app = create_app(s)
    for name, roles in (("adm", ["admin"]), ("trans", ["translator"]), ("appr", ["approver"]), ("appr2", ["approver"]), ("adj", ["adjudicator"]),
                        ("both", ["translator", "approver"]),
                        ("pub", ["publisher"]), ("gr", ["guide_reviewer"]), ("aud", ["auditor"])):
        make_user(app, name, roles)
    users = {}
    for n in ("adm", "trans", "appr", "appr2", "adj", "both", "pub", "gr", "aud"):
        a = Api(app)
        assert a.login(n).status_code == 200
        users[n] = a
    return app, s, clock, users


def ingest(a: Api, pdf: bytes | None = None, label: str = LABEL, **extra: str) -> Any:
    accepted = extra.pop("acceptedDate", "2026-01-01")
    q = f"labelFileId={label}&productId=1-1&productName=SYNTHETIC%20PRODUCT&synthetic=true&aliases=1-1,9-9&acceptedDate={accepted}"
    for k, v in extra.items():
        q += f"&{k}={v}"
    return a.c.post(f"/api/labels?{q}", content=pdf if pdf is not None else make_pdf([PAGE]), headers={"X-CSRF-Token": a.csrf, "Content-Type": "application/pdf"})


def stmts(a: Api, label: str = LABEL) -> dict[str, dict[str, Any]]:
    r = a.get(f"/api/labels/{label}/statements")
    assert r.status_code == 200, r.text
    return {s["en"]: s for s in r.json()["statements"]}


def sid(a: Api, text: str) -> str:
    return stmts(a)[text]["id"]


def qualify(app: Any, users: dict[str, Api], username: str, kind: str) -> str:
    row = app.state.con.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    existing = app.state.con.execute("SELECT qualification_id FROM qualifications WHERE user_id=? AND kind=? AND active=1", (row["id"], kind)).fetchone()
    if existing is not None:
        return str(existing["qualification_id"])
    response = users["adm"].post("/api/qualifications", {"userId": row["id"], "kind": kind, "credentialReference": f"SYNTHETIC-{kind}-CREDENTIAL"})
    assert response.status_code == 201, response.text
    return str(response.json()["qualificationId"])


def request_for(app: Any, users: dict[str, Api], text: str, *, translator: str = "trans", reviewer: str = "appr", label: str = LABEL) -> str:
    qualify(app, users, translator, "translator")
    qualify(app, users, reviewer, "reviewer")
    response = users["adm"].post("/api/translation-requests", {"labelFileId": label, "statementId": sid(users["adm"], text),
                                                                 "translator": translator, "reviewer": reviewer})
    assert response.status_code == 201, response.text
    return str(response.json()["requestId"])


# ------------------------------------------------------------------ ingestion
def test_only_an_admin_can_ingest_and_the_upload_is_validated(env) -> None:
    app, s, _, u = env
    assert ingest(u["trans"]).status_code == 403
    assert ingest(u["adm"], b"<html>not a pdf</html>").status_code == 422
    assert ingest(u["adm"], b"%PDF-1.4\n" + b"x" * (s.max_upload_bytes + 1)).status_code == 413
    assert ingest(u["adm"], b"%PDF-1.4 broken").status_code == 422
    r = ingest(u["adm"])
    assert r.status_code == 201 and r.json()["labelFileId"] == LABEL and r.json()["synthetic"] is True
    assert set(r.json()["aliases"]) == {"1-1", "9-9"}


def test_a_label_file_id_is_immutable(env) -> None:
    _, _, _, u = env
    assert ingest(u["adm"]).status_code == 201
    assert ingest(u["adm"]).status_code == 201  # identical bytes again: idempotent
    assert ingest(u["adm"], make_pdf([PAGE, ["PRECAUTIONARY STATEMENTS", "Another page."]])).status_code == 409


def test_the_stored_label_is_hash_verified_when_it_is_read_back(env) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    app.state.review._ex_cache.clear()
    blob_dir = s.snapshot_dir / "blobs"
    blob = next(p for p in blob_dir.rglob("*") if p.is_file())
    import os
    import stat

    os.chmod(blob, stat.S_IWRITE | stat.S_IREAD)
    blob.write_bytes(make_pdf([["PRECAUTIONARY STATEMENTS", "Swapped content."]]))
    r = u["trans"].get(f"/api/labels/{LABEL}/statements")
    assert r.status_code == 500 and "integrity" in r.json()["error"]


def test_internal_epa_lookup_and_exact_label_ingest_use_validated_response_paths(env, monkeypatch: pytest.MonkeyPatch) -> None:
    _app, _settings, _clock, users = env
    net = Net(pdf=make_pdf([PAGE]))

    def session_factory() -> EpaSession:
        return EpaSession(transport=httpx.MockTransport(net), sleep=lambda _seconds: None, clock=lambda: 0.0)

    monkeypatch.setattr(domain, "EpaSession", session_factory)
    found = users["adm"].get("/api/epa/products/352-384")
    assert found.status_code == 200
    body = found.json()
    assert body["state"] == "OK" and body["resolution"]["kind"] == "PREVIOUS_TRANSFER"
    assert body["resolution"]["preselected"] is None and body["products"][0]["productId"] == "61842-55"
    assert body["products"][0]["activeIngredients"][0]["name"] == "Methomyl"
    assert body["products"][0]["labels"][0]["labelFileId"] == LATEST.label_file_id
    wrong = users["adm"].post("/api/epa/ingest", {"queryRegNo": "352-384", "productId": "1-1", "labelFileId": LATEST.label_file_id})
    assert wrong.status_code == 409
    ingested = users["adm"].post("/api/epa/ingest", {"queryRegNo": "352-384", "productId": "61842-55", "labelFileId": LATEST.label_file_id})
    assert ingested.status_code == 201, ingested.text
    assert ingested.json()["sourceUrl"].endswith(LATEST.pdffile)
    assert all("epa.gov" in url or "ordspub" in url for url in net.calls)


# ------------------------------------------------------------------ statements and the reviewer-only candidate
def test_statements_show_reviewer_candidates_but_workers_never_see_them_in_a_package(env) -> None:
    _, _, _, u = env
    ingest(u["adm"])
    assert all("candidate" not in v for v in stmts(u["trans"]).values())  # a candidate is reviewer-only: translators get the published fields only (N1)
    s = stmts(u["appr"])
    assert all(v["status"] == "UNAVAILABLE" or v["status"] == "PENDING_REVIEW" for v in s.values()), {k: v["status"] for k, v in s.items()}
    assert s["Wear gloves while mixing."]["status"] == "PENDING_REVIEW"  # matches an UNVERIFIED guide entry
    assert s["Wear gloves while mixing."]["es"] is None and s["Wear gloves while mixing."]["candidate"]["origin"] == "GUIDE_UNVERIFIED"
    assert s["Do not enter the treated area for 12 hours."]["status"] == "UNAVAILABLE"


# ------------------------------------------------------------------ translation workflow
def test_translate_approve_build_publish_end_to_end(env) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    request_id = request_for(app, u, text)
    sub = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12})
    assert sub.status_code == 201 and sub.json()["state"] == "SUBMITTED" and sub.json()["problems"] == []
    sub_id = sub.json()["submissionId"]
    assert stmts(u["trans"])[text]["status"] == "PENDING_REVIEW" and stmts(u["trans"])[text]["es"] is None
    ok = u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"})
    assert ok.status_code == 200 and ok.json()["state"] == "APPROVED"
    done = stmts(u["trans"])[text]
    assert done["status"] == "HUMAN_REVIEWED" and done["es"] == ES12 and set(done["source"]) <= {"kind", "esSha256"}  # DEC-036: the worker projection names nobody
    assert "internal" not in done and "trans" not in json.dumps(done) and "appr" not in json.dumps(done)
    internal = stmts(u["appr"])[text]["internal"]["source"]  # the assigned reviewer reads the internal record
    assert internal["author"] == "trans" and internal["approvers"] == ["appr"]
    built = u["pub"].post(f"/api/labels/{LABEL}/package")
    assert built.status_code == 200, built.text
    h = built.json()["contentHash"]
    assert built.json()["coverage"]["humanReviewed"]["count"] == 1 and built.json()["synthetic"] is True
    pub = u["pub"].post(f"/api/packages/{h}/publish")
    assert pub.status_code == 200
    pkg_path = s.published_dir / pub.json()["path"]
    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    assert validate_package(pkg, json.loads((s.guide_dir / "entries.json").read_text(encoding="utf-8"))["entries"]) == []
    assert "candidate" not in json.dumps(pkg) and "[SYNTHETIC-ES-GLOVES]" not in json.dumps(pkg) and "[SYNTHETIC-ES-LID]" not in json.dumps(pkg)
    idx = json.loads((s.published_dir / "index.json").read_text(encoding="utf-8"))
    assert idx["synthetic"] is True and idx["products"][0]["productId"] == "1-1" and idx["products"][0]["labels"][0]["contentHash"] == h
    assert set(idx["products"][0]["aliases"]) >= {"1-1", "9-9"}


def test_the_author_cannot_approve_their_own_translation_over_http_and_the_refusal_is_audited(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    qualify(app, u, "both", "reviewer")  # qualified (by a different person), so the refusal below is the separation-of-duties rule itself
    request_id = request_for(app, u, text, translator="both", reviewer="appr")
    sub_id = u["both"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    r = u["both"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"})
    assert r.status_code == 403 and "separation of duties" in r.json()["error"]
    assert u["both"].get("/api/submissions?state=SUBMITTED").json()[0]["state"] == "SUBMITTED"
    assert any(x["action"] == "TRANSLATION_APPROVE_REFUSED" for x in audit.rows(app.state.con))
    assert u["appr"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"}).status_code == 200


def test_a_translator_cannot_approve_and_an_approver_cannot_submit(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    request_id = request_for(app, u, text)
    sub_id = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    assert u["trans"].post(f"/api/submissions/{sub_id}/decision", {"decision": "approve"}).status_code == 403
    assert u["appr"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).status_code == 403


def test_a_changed_number_blocks_approval_over_http(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    request_id = request_for(app, u, text)
    r = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": "SYNTHETIC no entre 24 horas"})  # ev-allow-spanish: synthetic
    assert any(p["code"] == "QUANTITY_VALUE" for p in r.json()["problems"])
    d = u["appr"].post(f"/api/submissions/{r.json()['submissionId']}/decision", {"decision": "approve", "acknowledgeWarnings": True, "note": "ok"})
    assert d.status_code == 409 and "hard check" in d.json()["error"]
    assert stmts(u["appr"])[text]["es"] is None


def test_disagreement_requires_a_distinct_qualified_adjudicator_before_publication(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    request_id = request_for(app, u, text)
    sub_id = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    disagreement = u["appr"].post(f"/api/submissions/{sub_id}/decision", {
        "decision": "disagree", "reviewerText": "SYNTHETIC ALT no 12 horas", "note": "Synthetic disagreement for workflow test."
    })  # ev-allow-spanish: synthetic workflow marker
    assert disagreement.status_code == 200 and disagreement.json()["state"] == "DISAGREEMENT"
    pending = stmts(u["appr"])[text]  # the assigned reviewer sees the candidate; the author does not (N1)
    assert pending["status"] == "PENDING_REVIEW" and pending["es"] is None and pending["candidate"]["reviewState"] == "DISAGREEMENT"
    assert "candidate" not in stmts(u["trans"])[text] and stmts(u["trans"])[text]["status"] == "PENDING_REVIEW"
    assert u["pub"].post(f"/api/labels/{LABEL}/package").status_code == 200  # pending remains English-only
    no_qualification = u["adj"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": "qual-none", "note": "x"})
    assert no_qualification.status_code == 403
    qid = qualify(app, u, "adj", "adjudicator")
    decided = u["adj"].post(f"/api/submissions/{sub_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid,
                                                                               "note": "Selected the translator version after comparing both records."})
    assert decided.status_code == 200 and decided.json()["state"] == "APPROVED" and decided.json()["adjudication"]["actor"] == "adj"
    approved = stmts(u["trans"])[text]
    assert approved["status"] == "HUMAN_REVIEWED" and "adjudication" not in approved["source"] and qid not in json.dumps(approved)  # DEC-036
    assert stmts(u["adj"])[text]["internal"]["source"]["adjudication"]["qualification"] == qid  # the adjudicator keeps the internal record


def test_assignment_rejects_missing_qualifications_and_same_person(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text_id = sid(u["adm"], "Do not enter the treated area for 12 hours.")
    missing = u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": text_id, "translator": "trans", "reviewer": "appr"})
    assert missing.status_code == 409
    qualify(app, u, "both", "translator")
    qualify(app, u, "both", "reviewer")
    same = u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": text_id, "translator": "both", "reviewer": "both"})
    assert same.status_code == 409 and "different" in same.json()["error"]


def test_submitting_for_an_unknown_statement_or_label_is_refused(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    qualify(app, u, "trans", "translator")
    qualify(app, u, "appr", "reviewer")
    assert u["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": "nope", "translator": "trans", "reviewer": "appr"}).status_code == 404
    assert u["adm"].post("/api/translation-requests", {"labelFileId": "NOPE", "statementId": "nope", "translator": "trans", "reviewer": "appr"}).status_code == 404


def test_a_newer_submission_supersedes_and_a_rejection_needs_a_reason(env) -> None:
    app, _, _, u = env
    ingest(u["adm"])
    text = "Do not enter the treated area for 12 hours."
    request1 = request_for(app, u, text)
    first = u["trans"].post("/api/submissions", {"requestId": request1, "esText": ES12}).json()["submissionId"]
    request2 = request_for(app, u, text)
    second = u["trans"].post("/api/submissions", {"requestId": request2, "esText": "SYNTHETIC no entre durante 12 horas"}).json()["submissionId"]  # ev-allow-spanish: synthetic
    states = {x["submissionId"]: x["state"] for x in u["appr"].get("/api/submissions").json()}
    assert states[first] == "SUPERSEDED" and states[second] == "SUBMITTED"
    assert u["appr"].post(f"/api/submissions/{second}/decision", {"decision": "reject"}).status_code == 409
    assert u["appr"].post(f"/api/submissions/{second}/decision", {"decision": "reject", "reason": "Wrong register."}).status_code == 200
    assert stmts(u["appr"])[text]["status"] == "REJECTED" and stmts(u["appr"])[text]["es"] is None


# ------------------------------------------------------------------ guide verification
def test_accepted_source_packet_import_is_restricted_and_stays_pending(env) -> None:
    _app, _settings, _clock, users = env
    imported = users["adm"].post("/api/source-candidates/import-accepted")
    assert imported.status_code == 201 and imported.json()["candidates"] == 35 and imported.json()["status"] == "HUMAN_REVIEW_REQUIRED"
    assert users["trans"].get("/api/source-candidates/087290-00035-20220824").status_code == 403
    packet = users["appr"].get("/api/source-candidates/087290-00035-20220824")
    assert packet.status_code == 200 and len(packet.json()["candidates"]) == 35 and packet.json()["pending"] == 35
    assert all(candidate["workerDisplayEligible"] is False and candidate["firstReview"] is None and candidate["independentReview"] is None
               and candidate["adjudication"] is None for candidate in packet.json()["candidates"])
    pair_id = packet.json()["candidates"][0]["pairId"]
    unauthorized = users["appr"].post(f"/api/source-candidates/{pair_id}/review", {
        "decision": "APPROVE", "qualificationId": "qual-not-recorded", "note": "Must be refused."
    })
    assert unauthorized.status_code == 403
    assert users["trans"].post(f"/api/source-candidates/{pair_id}/review", {
        "decision": "APPROVE", "qualificationId": "qual-not-recorded", "note": "Must be refused."
    }).status_code == 403
    assert users["adj"].post(f"/api/source-candidates/{pair_id}/adjudicate", {
        "decision": "APPROVE", "qualificationId": "qual-not-recorded", "note": "Must be refused."
    }).status_code == 403
    unchanged = users["appr"].get("/api/source-candidates/087290-00035-20220824").json()["candidates"][0]
    assert unchanged["status"] == "HUMAN_REVIEW_REQUIRED" and unchanged["workerDisplayEligible"] is False
    image = users["appr"].get("/api/source-candidates/087290-00035-20220824/pages/42.png")
    assert image.status_code == 200 and image.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_reviewers_keep_access_to_both_language_crops_and_full_bilingual_pages(env) -> None:
    """N2 closeout: the restricted evidence stays available to reviewer roles only (read from data/source-evidence, unchanged)."""
    import hashlib

    _app, _settings, _clock, users = env
    base = "/api/source-candidates/087290-00035-20220824"
    manifest = users["appr"].get(f"{base}/evidence")
    assert manifest.status_code == 200 and len(manifest.json()["occurrences"]) == 35
    occurrence = manifest.json()["occurrences"][0]
    for lang, side in (("en", "english"), ("es", "spanish")):
        crop = users["adj"].get(f"{base}/evidence/{occurrence['pairId']}/{lang}.png")
        assert crop.status_code == 200 and crop.content[:8] == b"\x89PNG\r\n\x1a\n"
        assert hashlib.sha256(crop.content).hexdigest() == occurrence[side]["crop"]["sha256"]
    page = users["aud"].get(f"{base}/evidence-pages/{occurrence['pageNumber']}.png")
    assert page.status_code == 200 and hashlib.sha256(page.content).hexdigest() == occurrence["pageImage"]["sha256"]
    for path in ("/evidence", f"/evidence/{occurrence['pairId']}/es.png", f"/evidence-pages/{occurrence['pageNumber']}.png"):
        assert users["trans"].get(base + path).status_code == 403 and users["pub"].get(base + path).status_code == 403
    assert users["appr"].get(f"{base}/evidence/NOPE/en.png").status_code == 404
    assert users["appr"].get(f"{base}/evidence/{occurrence['pairId']}/fr.png").status_code == 404
    assert users["appr"].get("/api/source-candidates/not-a-label/evidence").status_code == 404  # label ID must match the PPLS pattern
    assert users["appr"].get(f"{base}/evidence-pages/3.png").status_code == 404  # no evidence image for a main-label page


def test_accepted_import_registers_main_label_and_2018_supplement_separately_and_is_idempotent(env) -> None:
    _app, _settings, _clock, users = env
    assert users["adm"].post("/api/source-candidates/import-accepted").status_code == 201
    assert users["adm"].post("/api/source-candidates/import-accepted").status_code == 201  # re-import adds nothing
    packet = users["aud"].get("/api/source-candidates/087290-00035-20220824").json()
    documents = {d["kind"]: d for d in packet["documents"]}
    main, supplement = documents["MAIN_LABEL_FILE"], documents["BILINGUAL_SUPPLEMENTAL_MATERIAL"]
    assert (main["document_date"], main["page_start"], main["page_end"], main["approval_notation_date"]) == ("2022-08-24", 1, 40, None)
    assert (supplement["document_date"], supplement["approval_notation_date"], supplement["page_start"], supplement["page_end"]) == ("2018-08-31", "2018-11-14", 41, 49)
    assert main["document_id"] != supplement["document_id"] and main["product_id"] == supplement["product_id"] == "87290-35"
    assert len(packet["candidates"]) == 35 and packet["pending"] == 35
    assert {c["sourceDocumentId"] for c in packet["candidates"]} == {supplement["document_id"]}


# ------------------------------------------------------------------ source-candidate review workflow (SYNTHETIC pairs only)
SYN_SRC = "SYN-SRC-000001-20260101"


def synthetic_source_import(path: Path, *, tamper: str | None = None) -> Path:
    """35 SYNTHETIC placeholder pairs in the accepted-import shape. Real Paraquat associations are never reviewed in tests."""
    from ev_pipeline.util import portable_canonical, pretty_json, sha256_text

    supplement_id = f"{SYN_SRC}-supplement"
    candidates = []
    for n in range(1, 36):
        en, es = f"SYNTHETIC ENGLISH ROW {n:02d}", f"[SYNTHETIC-ES-ROW-{n:02d}]"
        candidates.append({"schemaVersion": "1.0.0", "pairId": f"{SYN_SRC}-p2-T1-R{n:02d}", "productId": "1-1", "labelFileId": SYN_SRC,
                           "sourceDocumentId": supplement_id, "page": 2, "table": 1, "row": n, "section": "PRECAUTIONARY",
                           "enTextVerbatim": en, "esTextVerbatim": es, "enSha256": sha256_text(en), "esSha256": sha256_text(es),
                           "unmappedGlyphs": False, "proposedBy": "synthetic-fixture", "status": "HUMAN_REVIEW_REQUIRED", "firstReview": None,
                           "independentReview": None, "disagreement": None, "adjudication": None, "workerDisplayEligible": False})
    common = {"schemaVersion": "1.0.0", "labelFileId": SYN_SRC, "productId": "1-1", "sourceUrl": "https://example.invalid/synthetic.pdf",
              "sha256": "ab" * 32, "bytes": 1, "provenanceNote": "SYNTHETIC test document."}
    documents = [{**common, "documentId": f"{SYN_SRC}-main", "kind": "MAIN_LABEL_FILE", "documentDate": "2026-01-01", "pageRange": [1, 1]},
                 {**common, "documentId": supplement_id, "kind": "BILINGUAL_SUPPLEMENTAL_MATERIAL", "documentDate": "2025-06-01",
                  "approvalNotationDate": "2025-07-01", "pageRange": [2, 2]}]
    body: dict[str, Any] = {"schemaVersion": "1.0.0", "datasetId": "synthetic-source-candidates", "documents": documents, "candidates": candidates}
    body["integritySha256"] = sha256_text(portable_canonical(body))
    if tamper == "text":
        candidates[0]["enTextVerbatim"] = "SYNTHETIC ENGLISH ROW CHANGED AFTER HASHING"
    elif tamper == "eligible":
        candidates[0]["workerDisplayEligible"] = True
        body["integritySha256"] = sha256_text(portable_canonical({k: v for k, v in body.items() if k != "integritySha256"}))
    path.write_text(pretty_json(body), encoding="utf-8")
    return path


def test_source_candidate_import_rejects_a_tampered_or_pre_approved_packet(env, tmp_path: Path) -> None:
    app, s, _, u = env
    s.accepted_candidates_path = synthetic_source_import(tmp_path / "tampered.json", tamper="text")
    assert u["adm"].post("/api/source-candidates/import-accepted").status_code == 422
    s.accepted_candidates_path = synthetic_source_import(tmp_path / "eligible.json", tamper="eligible")
    assert u["adm"].post("/api/source-candidates/import-accepted").status_code == 422
    assert app.state.con.execute("SELECT COUNT(*) AS n FROM source_candidates").fetchone()["n"] == 0


def test_independent_review_disagreement_adjudication_and_display_eligibility(env, tmp_path: Path) -> None:
    app, s, _, u = env
    s.accepted_candidates_path = synthetic_source_import(tmp_path / "synthetic.json")
    assert u["adm"].post("/api/source-candidates/import-accepted").status_code == 201
    make_user(app, "revadj", ["approver", "adjudicator"])
    u = {**u, "revadj": Api(app)}
    assert u["revadj"].login("revadj").status_code == 200
    q1, q2, qr = qualify(app, u, "appr", "reviewer"), qualify(app, u, "appr2", "reviewer"), qualify(app, u, "revadj", "reviewer")
    qa, qra = qualify(app, u, "adj", "adjudicator"), qualify(app, u, "revadj", "adjudicator")
    pairs = [c["pairId"] for c in u["appr"].get(f"/api/source-candidates/{SYN_SRC}").json()["candidates"]]
    agree, split, rejected, self_adjudicated = pairs[:4]

    def review(user: str, pair: str, decision: str, qid: str) -> Any:
        return u[user].post(f"/api/source-candidates/{pair}/review", {"decision": decision, "qualificationId": qid, "note": "Synthetic review note."})

    def adjudicate(user: str, pair: str, decision: str, qid: str) -> Any:
        return u[user].post(f"/api/source-candidates/{pair}/adjudicate", {"decision": decision, "qualificationId": qid, "note": "Synthetic adjudication note."})

    # unauthorized approval attempts change nothing
    assert review("trans", agree, "APPROVE", q1).status_code == 403  # no approver role
    assert review("aud", agree, "APPROVE", q1).status_code == 403  # auditors read only
    assert review("appr", agree, "APPROVE", q2).status_code == 403  # someone else's qualification
    assert adjudicate("appr", agree, "APPROVE", q1).status_code == 403  # approvers cannot adjudicate
    # first review, then an independent second review by a different qualified person
    first = review("appr", agree, "APPROVE", q1)
    assert first.status_code == 200 and first.json() == {"pairId": agree, "status": "INDEPENDENT_REVIEW_REQUIRED", "workerDisplayEligible": False}
    assert review("appr", agree, "APPROVE", q1).status_code == 409  # the same person cannot be the independent reviewer
    assert adjudicate("adj", agree, "APPROVE", qa).status_code == 409  # adjudication needs two reviews
    second = review("appr2", agree, "APPROVE", q2)
    assert second.status_code == 200 and second.json()["status"] == "INDEPENDENT_REVIEW_COMPLETE" and second.json()["workerDisplayEligible"] is False
    # disagreement, and a unanimous rejection that is final
    review("appr", split, "APPROVE", q1)
    assert review("appr2", split, "REJECT", q2).json()["status"] == "DISAGREEMENT"
    review("appr", rejected, "REJECT", q1)
    assert review("appr2", rejected, "REJECT", q2).json()["status"] == "REJECTED"
    assert adjudicate("adj", rejected, "APPROVE", qa).status_code == 409
    # the adjudicator must be distinct from both reviewers and hold an active adjudicator qualification
    review("appr", self_adjudicated, "APPROVE", q1)
    review("revadj", self_adjudicated, "APPROVE", qr)
    assert adjudicate("revadj", self_adjudicated, "APPROVE", qra).status_code == 409
    assert adjudicate("adj", agree, "APPROVE", "qual-not-recorded").status_code == 403
    decided = adjudicate("adj", agree, "APPROVE", qa)
    assert decided.status_code == 200 and decided.json() == {"pairId": agree, "status": "APPROVED_ASSOCIATION", "workerDisplayEligible": True}
    assert adjudicate("adj", split, "REJECT", qa).json() == {"pairId": split, "status": "REJECTED", "workerDisplayEligible": False}
    # recorded decisions are final: no re-review or re-adjudication can overwrite them
    assert review("revadj", agree, "REJECT", qr).status_code == 409
    assert adjudicate("adj", agree, "REJECT", qa).status_code == 409
    view = {c["pairId"]: c for c in u["aud"].get(f"/api/source-candidates/{SYN_SRC}").json()["candidates"]}
    assert view[agree]["status"] == "APPROVED_ASSOCIATION" and view[agree]["workerDisplayEligible"] is True
    assert (view[agree]["firstReview"]["actor"], view[agree]["independentReview"]["actor"], view[agree]["adjudication"]["actor"]) == ("appr", "appr2", "adj")
    assert view[split]["disagreement"] == {"firstDecision": "APPROVE", "secondDecision": "REJECT", "recordedAt": view[split]["disagreement"]["recordedAt"]}
    assert [p for p, c in view.items() if c["workerDisplayEligible"]] == [agree]
    assert sum(c["status"] == "HUMAN_REVIEW_REQUIRED" for c in view.values()) == 31
    actions = [r["action"] for r in audit.rows(app.state.con)]
    assert actions.count("SOURCE_CANDIDATE_ADJUDICATED") == 2 and actions.count("SOURCE_CANDIDATE_REVIEWED") == 8


def test_guide_verification_is_role_gated_stale_proof_and_pairing_aware(env) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    e1 = guide_entry("G1", "Wear gloves while mixing.", ES_GLOVES)
    body = {"entryId": "G1", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": e1["enSha256"], "seenEsSha256": e1["esSha256"]}
    assert u["trans"].post("/api/guide/verify", body).status_code == 403
    assert u["gr"].post("/api/guide/verify", {**body, "seenEsSha256": "0" * 64}).status_code == 409  # the reviewer saw different text
    g2 = guide_entry("G2", "Keep the lid closed.", "[SYNTHETIC-ES-LID]", pairing="MISALIGNED")
    refuse = u["gr"].post("/api/guide/verify", {"entryId": "G2", "status": "VERIFIED", "reviewRole": "ES-reviewer", "seenEnSha256": g2["enSha256"], "seenEsSha256": g2["esSha256"]})
    assert refuse.status_code == 409 and "pairing" in refuse.json()["error"]
    assert u["gr"].post("/api/guide/verify", body).status_code == 200
    assert stmts(u["trans"])["Wear gloves while mixing."]["status"] == "VERIFIED_GUIDE_EXACT" and stmts(u["trans"])["Wear gloves while mixing."]["es"] == ES_GLOVES
    acts = [r["action"] for r in audit.rows(app.state.con)]
    assert "GUIDE_VERIFIED" in acts and "GUIDE_VERIFY_REFUSED" in acts


def test_guide_listing_filters_by_status_and_paginates(env) -> None:
    _, _, _, u = env
    r = u["gr"].get("/api/guide/entries?status=NEEDS_MANUAL&limit=1").json()
    assert r["total"] == 2 and len(r["entries"]) == 1
    assert u["gr"].get("/api/guide/entries?status=VERIFIED").json()["total"] == 0
    assert u["gr"].get("/api/guide/entries?status=EVIL").status_code == 422


# ------------------------------------------------------------------ packages
def test_only_a_publisher_can_build_and_a_package_is_revalidated_at_publish_time(env) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    assert u["trans"].post(f"/api/labels/{LABEL}/package").status_code == 403
    h = u["pub"].post(f"/api/labels/{LABEL}/package").json()["contentHash"]
    body = json.loads(app.state.con.execute("SELECT body FROM packages WHERE content_hash=?", (h,)).fetchone()["body"])
    body["statements"][0]["status"] = "VERIFIED_GUIDE_EXACT"  # a stored package tampered with after validation
    body["statements"][0]["es"] = "[SYNTHETIC-ES-FORGED]"
    app.state.con.execute("UPDATE packages SET body=? WHERE content_hash=?", (json.dumps(body), h))
    r = u["pub"].post(f"/api/packages/{h}/publish")
    assert r.status_code == 422 and r.json()["problems"]
    assert not (s.published_dir / "index.json").exists() or "FORGED" not in (s.published_dir / "index.json").read_text(encoding="utf-8")


def test_human_verifying_a_guide_entry_does_not_bypass_the_incomplete_g1_release_gate(env) -> None:
    app, _s, _, u = env
    ingest(u["adm"])
    e1 = guide_entry("G1", "Wear gloves while mixing.", ES_GLOVES)
    verified = u["gr"].post("/api/guide/verify", {"entryId": "G1", "status": "VERIFIED", "reviewRole": "ES-reviewer",
                                                          "seenEnSha256": e1["enSha256"], "seenEsSha256": e1["esSha256"]})
    assert verified.status_code == 200
    r = u["pub"].post(f"/api/labels/{LABEL}/package")
    assert r.status_code == 422 and any("G1_GUIDE_GATE" in p for p in r.json()["problems"])
    assert app.state.con.execute("SELECT COUNT(*) AS n FROM packages").fetchone()["n"] == 0


def test_a_second_publish_supersedes_the_first_and_the_index_points_at_the_new_one(env) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    h1 = u["pub"].post(f"/api/labels/{LABEL}/package").json()["contentHash"]
    u["pub"].post(f"/api/packages/{h1}/publish")
    text = "Do not enter the treated area for 12 hours."
    request_id = request_for(app, u, text)
    sub = u["trans"].post("/api/submissions", {"requestId": request_id, "esText": ES12}).json()["submissionId"]
    u["appr"].post(f"/api/submissions/{sub}/decision", {"decision": "approve"})
    h2 = u["pub"].post(f"/api/labels/{LABEL}/package").json()["contentHash"]
    assert h2 != h1
    u["pub"].post(f"/api/packages/{h2}/publish")
    states = {p["contentHash"]: p["state"] for p in u["pub"].get("/api/packages").json()}
    assert states == {h1: "SUPERSEDED", h2: "PUBLISHED"}
    idx = json.loads((s.published_dir / "index.json").read_text(encoding="utf-8"))
    assert [l["contentHash"] for l in idx["products"][0]["labels"]] == [h2]


# ------------------------------------------------------------------ official pairings over HTTP
EN_COL = ["Keep the blue box closed and store it in the", "dark room for the whole day.", "Do not open the red box without the help of", "a trained person near the door."]
ES_COL = ["Mantenga la caja azul cerrada y guardela en la", "habitacion oscura durante todo el dia.", "No abra la caja roja sin la ayuda de", "una persona capacitada cerca de la puerta."]  # ev-allow-spanish: synthetic


def test_official_pairing_requires_an_approver_then_publishes_with_provenance(env) -> None:
    app, s, _, u = env
    assert ingest(u["adm"], make_two_column_pdf("PRECAUTIONARY STATEMENTS", EN_COL, ES_COL), label="SYN-BI-1", acceptedDate="2025-01-01").status_code == 201
    pairs = u["appr"].get("/api/labels/SYN-BI-1/official-pairs").json()
    assert pairs and not pairs[0]["confirmed"] and pairs[0]["offerable"]
    pid = pairs[0]["pairId"]
    assert u["trans"].post(f"/api/labels/SYN-BI-1/official-pairs/{pid}/confirm", {}).status_code == 403
    assert all(x["es"] is None for x in stmts(u["trans"], "SYN-BI-1").values())
    assert u["appr"].post(f"/api/labels/SYN-BI-1/official-pairs/{pid}/confirm", {}).status_code == 403  # an approver without a recorded qualification (D-07)
    qualify(app, u, "appr", "reviewer")
    r = u["appr"].post(f"/api/labels/SYN-BI-1/official-pairs/{pid}/confirm", {})
    assert r.status_code == 200 and r.json()["status"] == "VERIFIED_OFFICIAL_LABEL"
    official = [x for x in stmts(u["trans"], "SYN-BI-1").values() if x["status"] == "VERIFIED_OFFICIAL_LABEL"]
    assert len(official) == 1 and "confirmedBy" not in official[0]["source"] and official[0]["es"] == pairs[0]["es"]  # DEC-036: internal-only
    assert [x for x in stmts(u["appr"], "SYN-BI-1").values() if x["status"] == "VERIFIED_OFFICIAL_LABEL"][0]["internal"]["source"]["confirmedBy"] == "appr"
    h = u["pub"].post("/api/labels/SYN-BI-1/package").json()["contentHash"]
    assert u["pub"].post(f"/api/packages/{h}/publish").status_code == 200
    assert u["appr"].get("/api/labels/SYN-BI-1/official-pairs").json()[0]["confirmed"] is True


# ------------------------------------------------------------------ evidence, dashboard, export
def test_evidence_image_is_a_png_of_the_requested_page_and_validates_input(env) -> None:
    _, _, _, u = env
    ingest(u["adm"])
    r = u["trans"].get(f"/api/labels/{LABEL}/pages/1.png?bbox=72,80,400,92")
    assert r.status_code == 200 and r.content[:8] == b"\x89PNG\r\n\x1a\n" and r.headers["content-type"] == "image/png"
    assert u["trans"].get(f"/api/labels/{LABEL}/pages/99.png").status_code == 404
    assert u["trans"].get(f"/api/labels/{LABEL}/pages/1.png?bbox=a,b").status_code == 422
    assert u["trans"].get("/api/labels/NOPE/pages/1.png").status_code == 404


def test_dashboard_reports_per_status_counts_never_one_combined_figure_and_keeps_g1_incomplete(env, tmp_path: Path) -> None:
    app, s, _, u = env
    g1 = Path(__file__).resolve().parents[2] / "reports" / "g1" / "FINAL-G1-RESULTS.json"
    if g1.exists():
        s.g1_results = g1
    ingest(u["adm"])
    d = u["appr"].get("/api/dashboard").json()
    assert d["statusTotals"]["UNAVAILABLE"] >= 1 and d["auditChainProblems"] == []
    assert "coverage" not in {k.lower() for k in d} and "overall" not in json.dumps(d).lower()
    if g1.exists():
        assert d["g1"]["gateStatus"] == "INCOMPLETE" and d["g1"]["annotationComplete"] is False and "null" in d["g1"]["humanDependentMetrics"]


def test_statements_export_is_json_and_audit_export_is_csv(env) -> None:
    _, _, _, u = env
    ingest(u["adm"])
    r = u["pub"].get(f"/api/export/labels/{LABEL}/statements.json")
    assert r.status_code == 200 and json.loads(r.text)["label"]["labelFileId"] == LABEL
    c = u["aud"].get("/api/export/audit.csv")
    assert c.status_code == 200 and c.text.splitlines()[0] == "seq,ts,actor,action,subject,detail" and "LABEL_INGESTED" in c.text


# ------------------------------------------------------------------ backup and restore
def test_backup_and_restore_round_trip_keeps_users_labels_and_a_valid_audit_chain(env, tmp_path: Path) -> None:
    app, s, _, u = env
    ingest(u["adm"])
    out = tmp_path / "b.zip"
    cli.backup(s.data_dir, out)
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
    assert "review.db" in names and any(n.startswith("snapshots/") for n in names)
    target = tmp_path / "restored"
    cli.restore(target, out)
    app2 = create_app(Settings(data_dir=target, guide_dir=s.guide_dir, clock=Clock(), secure_cookies=False, argon2_time_cost=1, argon2_memory_kib=8 * 1024))
    assert audit.verify(app2.state.con) == []
    a = Api(app2)
    assert a.login("adm").status_code == 200 and [l["labelFileId"] for l in a.get("/api/labels").json()] == [LABEL]
    assert a.get(f"/api/labels/{LABEL}/statements").status_code == 200
    with pytest.raises(SystemExit):
        cli.restore(target, out)  # never overwrites an existing database


def test_restore_refuses_archives_with_path_traversal(tmp_path: Path) -> None:
    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("../escape.txt", "x")
    with pytest.raises(SystemExit, match="unsafe path"):
        cli.restore(tmp_path / "t", evil)
    assert not (tmp_path / "escape.txt").exists()


def test_migrations_are_idempotent_and_recorded(env) -> None:
    from ev_service.db import MIGRATIONS, migrate

    app, *_ = env
    assert migrate(app.state.con, app.state.settings.clock) == []
    recorded = [r["version"] for r in app.state.con.execute("SELECT version FROM schema_migrations ORDER BY version")]
    assert recorded == [version for version, _ in MIGRATIONS] == [1, 2, 3]
    assert datetime.fromisoformat(app.state.con.execute("SELECT applied_at FROM schema_migrations").fetchone()["applied_at"]) <= datetime.fromisoformat("2026-01-02T00:00:00+00:00") + timedelta(days=1)


def test_application_initialises_the_full_schema_and_restarts_without_reapplying_migrations(env) -> None:
    from ev_service.db import migrate

    app, s, _, _ = env
    tables = {r["name"] for r in app.state.con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"users", "audit_log", "labels", "submissions", "qualifications", "translation_requests", "source_documents", "source_candidates"} <= tables
    restarted = create_app(s)  # same data directory, as after a service restart
    assert migrate(restarted.state.con, s.clock) == []
    assert [r["version"] for r in restarted.state.con.execute("SELECT version FROM schema_migrations ORDER BY version")] == [1, 2, 3]
    assert audit.verify(restarted.state.con) == []
    assert Api(restarted).login("adm").status_code == 200


def test_a_version_1_database_is_upgraded_in_place(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ev_service import db

    con = db.connect(tmp_path / "old.db")
    clock = Clock()
    with monkeypatch.context() as patch:
        patch.setattr(db, "MIGRATIONS", db.MIGRATIONS[:1])
        assert db.migrate(con, clock) == [1]
    assert "request_id" not in {r["name"] for r in con.execute("PRAGMA table_info(submissions)")}
    assert db.migrate(con, clock) == [2, 3]
    columns = {r["name"] for r in con.execute("PRAGMA table_info(submissions)")}
    assert {"request_id", "assigned_reviewer", "translator_qualification", "reviewer_qualification", "review", "adjudication"} <= columns
    assert {"source_documents", "source_candidates"} <= {r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
