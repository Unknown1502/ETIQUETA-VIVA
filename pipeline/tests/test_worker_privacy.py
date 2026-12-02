"""DEC-036 / N11: the worker data boundary. SYNTHETIC users, labels and Spanish placeholders only; no real reviewer or approval exists here.

Sentinel values are planted in the INTERNAL review records (usernames, qualification references, notes, the rejected alternative, the adjudication
note, the official-label confirmer). None may appear in anything a worker, or a role without review access, can read: the package JSON (database
body and the published file), the package listing, the statements view and its export, the submissions list, error bodies. The same values MUST stay
available through the authorized internal and audit pathways, and no content becomes worker-eligible because of the projection.
"""
# ruff: noqa: E501

from __future__ import annotations

import copy
import json
from typing import Any

import pytest
from pdfgen import make_pdf, make_two_column_pdf
from test_service_security import Api, Clock, make_user
from test_service_workflow import EN_COL, ES_COL, PAGE, guide_entry, ingest

from ev_pipeline.translate.package import content_hash, coverage, validate_package
from ev_pipeline.translate.worker_projection import ProjectionError, find_prohibited, source_problems, worker_source
from ev_service.app import create_app
from ev_service.config import Settings

AUTHOR, REVIEWER, CONFIRMER, ADJUDICATOR = "PRIVATE_AUTHOR_NAME_SENTINEL", "PRIVATE_REVIEWER_NAME_SENTINEL", "OFFICIAL_CONFIRMEDBY_SENTINEL", "ADJUDICATOR_ACCOUNT"
NOTE, QUAL, ALT, ADJ = "PRIVATE_NOTE_SENTINEL", "PRIVATE_QUALIFICATION_SENTINEL", "REJECTED_ALTERNATIVE_SENTINEL", "INTERNAL_ADJUDICATION_SENTINEL"
SENTINELS = (AUTHOR, REVIEWER, NOTE, QUAL, ALT, ADJ, CONFIRMER)
TAIL = "no entre 12 horas"  # ev-allow-spanish: synthetic placeholder so the number and negation checks pass
S2 = "Do not enter the treated area for 12 hours."
ACCOUNTS = {"adm": ["admin"], AUTHOR: ["translator"], "bob": ["translator"], REVIEWER: ["approver"], CONFIRMER: ["approver"], ADJUDICATOR: ["adjudicator"], "audt": ["auditor"], "pubr": ["publisher"]}


def leaked(text: str) -> list[str]:
    return [s for s in SENTINELS if s in text]


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory):
    """One throwaway service for the module (the tests only read it or rebuild packages, which is idempotent)."""
    tmp_path = tmp_path_factory.mktemp("worker-privacy")
    guide = tmp_path / "guide"
    guide.mkdir()
    (guide / "entries.json").write_text(json.dumps({"entries": [guide_entry("G1", "Wear gloves while mixing.", "[SYNTHETIC-ES-GLOVES]")]}), encoding="utf-8")
    settings = Settings(data_dir=tmp_path / "data", guide_dir=guide, clock=Clock(), secure_cookies=False, argon2_time_cost=1, argon2_memory_kib=8 * 1024, max_upload_bytes=300_000)
    app = create_app(settings)
    for name, roles in ACCOUNTS.items():
        make_user(app, name, roles)
    users: dict[str, Api] = {}
    for name in ACCOUNTS:
        users[name] = Api(app)
        assert users[name].login(name).status_code == 200

    def uid(name: str) -> int:
        return int(app.state.con.execute("SELECT id FROM users WHERE username=?", (name,)).fetchone()["id"])

    def qualify(name: str, kind: str) -> str:
        r = users["adm"].post("/api/qualifications", {"userId": uid(name), "kind": kind, "credentialReference": QUAL})
        assert r.status_code == 201, r.text
        return str(r.json()["qualificationId"])

    qualify(AUTHOR, "translator")
    qualify(REVIEWER, "reviewer")
    qualify(CONFIRMER, "reviewer")
    adj_q = qualify(ADJUDICATOR, "adjudicator")
    labels: dict[str, str] = {}

    def human(tag: str, index: int, outcome: str) -> str:
        label = f"SYN-30000{index}-00001-20260101"
        assert ingest(users["adm"], make_pdf([PAGE + [f"Marker line {index}."]]), label).status_code == 201  # distinct bytes per label (N12)
        statement = next(s["id"] for s in users["adm"].get(f"/api/labels/{label}/statements").json()["statements"] if s["en"] == S2)
        req = users["adm"].post("/api/translation-requests", {"labelFileId": label, "statementId": statement, "translator": AUTHOR, "reviewer": REVIEWER}).json()["requestId"]
        sub = users[AUTHOR].post("/api/submissions", {"requestId": req, "esText": f"[TXT-{tag}] {TAIL}"}).json()["submissionId"]
        base = f"/api/submissions/{sub}"
        if outcome in ("disagree", "adjudicated", "adjudicated_reject"):
            assert users[REVIEWER].post(f"{base}/decision", {"decision": "disagree", "reviewerText": f"[{ALT}] {TAIL}", "note": NOTE}).status_code == 200
        if outcome == "adjudicated":
            assert users[ADJUDICATOR].post(f"{base}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": adj_q, "note": ADJ}).status_code == 200
        if outcome == "adjudicated_reject":
            assert users[ADJUDICATOR].post(f"{base}/adjudicate", {"selection": "REJECT", "qualificationId": adj_q, "note": ADJ}).status_code == 200
        if outcome == "approved":
            assert users[REVIEWER].post(f"{base}/decision", {"decision": "approve", "note": NOTE}).status_code == 200
        if outcome == "rejected":
            assert users[REVIEWER].post(f"{base}/decision", {"decision": "reject", "reason": NOTE}).status_code == 200
        if outcome == "stale":
            assert users[REVIEWER].post(f"{base}/decision", {"decision": "approve", "note": NOTE}).status_code == 200
            app.state.con.execute("UPDATE submissions SET label_sha256=? WHERE submission_id=?", ("0" * 64, sub))  # the label changed after approval
        labels[tag] = label
        return label

    for index, (tag, outcome) in enumerate((("ADJUDICATED", "adjudicated"), ("APPROVED", "approved"), ("REJECTED", "rejected"), ("DISAGREEMENT", "disagree"),
                                             ("PENDING", "pending"), ("ADJREJECT", "adjudicated_reject"), ("STALE", "stale"))):
        human(tag, index, outcome)
    assert ingest(users["adm"], make_two_column_pdf("PRECAUTIONARY STATEMENTS", EN_COL, ES_COL), label="SYN-BI-1", acceptedDate="2025-01-01").status_code == 201
    pairs = users[CONFIRMER].get("/api/labels/SYN-BI-1/official-pairs").json()
    assert users[CONFIRMER].post(f"/api/labels/SYN-BI-1/official-pairs/{pairs[0]['pairId']}/confirm", {"note": NOTE}).status_code == 200
    labels["OFFICIAL"] = "SYN-BI-1"
    return app, settings, users, labels


def build_and_publish(app: Any, settings: Settings, users: dict[str, Api], label: str) -> tuple[dict[str, Any], str, str]:
    built = users["pubr"].post(f"/api/labels/{label}/package")
    assert built.status_code == 200, built.text
    h = built.json()["contentHash"]
    body = app.state.con.execute("SELECT body FROM packages WHERE content_hash=?", (h,)).fetchone()["body"]
    assert users["pubr"].post(f"/api/packages/{h}/publish").status_code == 200
    published = (settings.published_dir / "packages" / label / f"{h}.json").read_text(encoding="utf-8")
    return json.loads(body), body, published


EVERY_LABEL = ("ADJUDICATED", "APPROVED", "REJECTED", "DISAGREEMENT", "PENDING", "ADJREJECT", "STALE", "OFFICIAL")


@pytest.mark.parametrize("tag", EVERY_LABEL)
def test_no_sentinel_reaches_the_package_json_the_published_file_or_the_listing(world, tag: str) -> None:
    app, settings, users, labels = world
    pkg, body, published = build_and_publish(app, settings, users, labels[tag])
    assert leaked(body) == [] and leaked(published) == [], (tag, leaked(body), leaked(published))
    assert validate_package(pkg, None) == [] or all("GUIDE" in str(p) for p in validate_package(pkg, None))
    assert find_prohibited([s for s in pkg["statements"]]) == []
    assert leaked(users["pubr"].get("/api/packages").text) == [] and leaked(users["audt"].get("/api/packages").text) == []


@pytest.mark.parametrize("tag", EVERY_LABEL)
@pytest.mark.parametrize("viewer", [AUTHOR, "bob", "pubr", "adm"])
def test_no_sentinel_reaches_the_statements_view_the_export_or_the_submission_list_of_a_role_without_review_access(world, viewer: str, tag: str) -> None:
    app, settings, users, labels = world
    label = labels[tag]
    for url in (f"/api/labels/{label}/statements", f"/api/export/labels/{label}/statements.json", "/api/submissions"):
        if url == "/api/submissions" and viewer == AUTHOR:
            continue  # the author's own submission view follows the N1 release rules (a review participant, not a worker); an open owner choice, see the report
        r = users[viewer].get(url)
        assert leaked(r.text) == [], (viewer, url, leaked(r.text))
    rows = users[viewer].get(f"/api/labels/{label}/statements").json()["statements"]
    assert all("internal" not in r and "candidate" not in r and "ids" not in r and "reasons" not in r and "approvals" not in r for r in rows)
    assert all(set(r) <= {"id", "section", "route", "en", "status", "es", "enSha256", "esSha256", "page", "bbox", "synthetic", "source", "evidence"} for r in rows)


def test_error_bodies_never_carry_a_sentinel(world) -> None:
    app, settings, users, labels = world
    sub = app.state.con.execute("SELECT submission_id FROM submissions LIMIT 1").fetchone()["submission_id"]
    responses = [users["bob"].post(f"/api/submissions/{sub}/decision", {"decision": "approve"}), users["adm"].post(f"/api/submissions/{sub}/adjudicate", {"selection": "REJECT", "qualificationId": "qual-x", "note": "n"}),
                 users["bob"].get(f"/api/audit/records/{labels['ADJUDICATED']}"), users["adm"].get(f"/api/audit/records/{labels['ADJUDICATED']}"), users["pubr"].get("/api/audit"),
                 users["bob"].get("/api/labels/NO-SUCH/statements"), users["pubr"].get("/api/nope")]
    for r in responses:
        assert r.status_code in (403, 404, 405), r.status_code
        assert leaked(r.text) == []


# ------------------------------------------------------------------ eligibility: the projection changes shape, never eligibility
def test_only_fully_approved_content_reaches_the_worker_projection(world) -> None:
    app, settings, users, labels = world
    status = {}
    for tag in EVERY_LABEL:
        pkg, _, _ = build_and_publish(app, settings, users, labels[tag])
        row = [s for s in pkg["statements"] if s["en"] == S2 or tag == "OFFICIAL"]
        status[tag] = {s["status"] for s in row}
        for s in row:
            if s["status"] not in ("HUMAN_REVIEWED", "VERIFIED_OFFICIAL_LABEL"):
                assert s["es"] is None and s["esSha256"] is None and "source" not in s, (tag, s["status"])  # no Spanish, no hash, no source
    assert status["ADJUDICATED"] == {"HUMAN_REVIEWED"} and status["APPROVED"] == {"HUMAN_REVIEWED"}
    assert status["REJECTED"] == {"REJECTED"} and status["ADJREJECT"] == {"REJECTED"}  # a rejection never becomes publishable
    assert status["DISAGREEMENT"] == {"PENDING_REVIEW"} and status["PENDING"] == {"PENDING_REVIEW"} and status["STALE"] == {"STALE_VERSION"}
    assert "VERIFIED_OFFICIAL_LABEL" in status["OFFICIAL"]


def test_the_rejected_alternative_and_every_other_private_field_stay_out_of_an_adjudicated_package(world) -> None:
    app, settings, users, labels = world
    pkg, body, _ = build_and_publish(app, settings, users, labels["ADJUDICATED"])
    statement = next(s for s in pkg["statements"] if s["status"] == "HUMAN_REVIEWED")
    assert set(statement["source"]) <= {"kind", "esSha256"} and statement["source"]["kind"] == "HUMAN"
    assert ALT not in body and "reviewerText" not in body and "adjudication" not in body and "qual-" not in body


# ------------------------------------------------------------------ the full internal record stays available to authorized pathways
def test_the_internal_record_is_kept_and_reachable_only_through_authorized_pathways(world) -> None:
    app, settings, users, labels = world
    label = labels["ADJUDICATED"]
    internal = lambda who: next(r for r in users[who].get(f"/api/labels/{label}/statements").json()["statements"] if r["en"] == S2).get("internal")  # noqa: E731
    assigned = internal(REVIEWER)["source"]
    assert assigned["author"] == AUTHOR and assigned["reviewer"] == REVIEWER and assigned["review"]["note"] == NOTE and assigned["review"]["reviewerText"].startswith(f"[{ALT}]")
    assert internal(ADJUDICATOR)["source"]["adjudication"]["note"] == ADJ and internal("audt")["source"]["review"]["actor"] == REVIEWER
    assert internal(CONFIRMER) is None  # an unassigned approver reads no one else's human record
    assert internal(AUTHOR) is None  # the author reads their own submission through /api/submissions, never the internal record
    official = next(r for r in users[CONFIRMER].get("/api/labels/SYN-BI-1/statements").json()["statements"] if r["status"] == "VERIFIED_OFFICIAL_LABEL")
    assert official["internal"]["source"]["confirmedBy"] == CONFIRMER and official["internal"]["source"]["note"] == NOTE  # preserved internally
    assert "confirmedBy" not in official["source"] and "note" not in official["source"]  # and absent from the worker projection


def test_the_restricted_audit_projection_is_auditor_only_and_complete(world) -> None:
    app, settings, users, labels = world
    label = labels["ADJUDICATED"]
    for who in ("adm", AUTHOR, "bob", REVIEWER, ADJUDICATOR, "pubr"):
        r = users[who].get(f"/api/audit/records/{label}")
        assert r.status_code == 403 and "requires one of the roles: auditor" in r.json()["error"], who  # admin does not qualify
    assert Api(app).get(f"/api/audit/records/{label}").status_code == 401
    before = app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='AUDIT_RECORDS_READ'").fetchone()[0]
    record = users["audt"].get(f"/api/audit/records/{label}")
    assert record.status_code == 200
    body = record.json()
    assert all(s in record.text for s in (AUTHOR, REVIEWER, NOTE, QUAL, ALT, ADJ))  # complete historical evidence for the audit
    statement = next(s for s in body["statements"] if s["en"] == S2)
    assert statement["workerSource"]["kind"] == "HUMAN" and statement["internalSource"]["author"] == AUTHOR and len(statement["submissions"]) == 1
    assert any(q["credentialReference"] == QUAL and q["holder"] == AUTHOR for q in body["qualifications"])
    assert app.state.con.execute("SELECT COUNT(*) FROM audit_log WHERE action='AUDIT_RECORDS_READ'").fetchone()[0] == before + 1  # reading the evidence is itself audited
    official = users["audt"].get("/api/audit/records/SYN-BI-1").json()
    assert official["officialConfirmations"][0]["confirmedBy"] == CONFIRMER


def test_historical_review_records_are_preserved_in_the_database(world) -> None:
    app, settings, users, labels = world
    build_and_publish(app, settings, users, labels["ADJUDICATED"])
    row = app.state.con.execute("SELECT review, adjudication, author FROM submissions WHERE label_file_id=?", (labels["ADJUDICATED"],)).fetchone()
    assert NOTE in row["review"] and ALT in row["review"] and ADJ in row["adjudication"] and row["author"] == AUTHOR  # nothing was migrated or discarded
    confirmation = app.state.con.execute("SELECT record_json, confirmed_by FROM official_confirmations").fetchone()
    assert NOTE in confirmation["record_json"] and confirmation["confirmed_by"] == CONFIRMER


# ------------------------------------------------------------------ provenance stays sufficient, and the validator is strict
def test_official_label_provenance_stays_sufficient_for_a_worker(world) -> None:
    app, settings, users, labels = world
    pkg, _, _ = build_and_publish(app, settings, users, labels["OFFICIAL"])
    statement = next(s for s in pkg["statements"] if s["status"] == "VERIFIED_OFFICIAL_LABEL")
    source = statement["source"]
    for key in ("labelFileId", "documentId", "documentSha256", "labelSha256", "documentVersionDate", "enPage", "esPage", "enBbox", "esBbox", "sourceUrl", "productId"):
        assert source[key], key
    assert source["documentSha256"] == pkg["label"]["sha256"] and source["labelFileId"] == pkg["label"]["labelFileId"] and statement["page"] and statement["bbox"]
    for key in ("labelFileId", "documentSha256", "esPage", "enPage", "documentVersionDate"):  # missing or mismatched provenance is rejected
        broken = copy.deepcopy(pkg)
        del next(s for s in broken["statements"] if s["status"] == "VERIFIED_OFFICIAL_LABEL")["source"][key]
        broken["contentHash"] = content_hash(broken)
        assert any(p.code in ("WORKER_SOURCE", "OFFICIAL_IDENTITY", "PROVENANCE") for p in validate_package(broken, None)), key
    wrong = copy.deepcopy(pkg)
    next(s for s in wrong["statements"] if s["status"] == "VERIFIED_OFFICIAL_LABEL")["source"]["documentSha256"] = "0" * 64
    wrong["contentHash"] = content_hash(wrong)
    assert "OFFICIAL_IDENTITY" in {p.code for p in validate_package(wrong, None)}


def _tamper(pkg: dict[str, Any], status: str, change: Any) -> list[str]:
    broken = copy.deepcopy(pkg)
    change(next(s for s in broken["statements"] if s["status"] == status))
    broken["coverage"] = coverage([s["status"] for s in broken["statements"]])
    broken["contentHash"] = content_hash(broken)
    return [str(p) for p in validate_package(broken, None)]


@pytest.mark.parametrize("key", ["confirmedBy", "note", "author", "reviewer", "approvers", "translatorQualification", "reviewerQualification", "review", "adjudication",
                                 "requestId", "submissionId", "approvedAt", "acknowledged", "associatedBy", "reviewerText", "qualification"])
def test_a_prohibited_or_unknown_key_in_a_source_rejects_the_package_even_after_rehashing(world, key: str) -> None:
    app, settings, users, labels = world
    human, _, _ = build_and_publish(app, settings, users, labels["ADJUDICATED"])
    official, _, _ = build_and_publish(app, settings, users, labels["OFFICIAL"])
    assert any("WORKER_SOURCE" in p for p in _tamper(human, "HUMAN_REVIEWED", lambda s: s["source"].__setitem__(key, "PRIVATE_NOTE_SENTINEL")))
    assert any("WORKER_SOURCE" in p for p in _tamper(official, "VERIFIED_OFFICIAL_LABEL", lambda s: s["source"].__setitem__(key, "PRIVATE_NOTE_SENTINEL")))


def test_nested_prohibited_keys_and_unknown_statement_keys_are_rejected(world) -> None:
    app, settings, users, labels = world
    human, _, _ = build_and_publish(app, settings, users, labels["ADJUDICATED"])
    assert any("WORKER" in p for p in _tamper(human, "HUMAN_REVIEWED", lambda s: s["source"].__setitem__("esSha256", {"deep": {"note": "x"}})))
    assert any("WORKER_PROJECTION" in p for p in _tamper(human, "HUMAN_REVIEWED", lambda s: s.__setitem__("review", {"actor": "x"})))
    assert any("WORKER_PROJECTION" in p for p in _tamper(human, "HUMAN_REVIEWED", lambda s: s.__setitem__("evidenceNote", "x")))


def test_the_projection_function_itself_is_an_allowlist() -> None:
    internal = {"kind": "OFFICIAL_LABEL", "productId": "1-1", "labelFileId": "L", "documentId": "L", "documentVersionDate": "2025-01-01", "documentSha256": "a" * 64, "documentBytes": 1,
                "sourceUrl": "u", "labelSha256": "a" * 64, "extractionState": "EXTRACTED", "extractionMethod": "m", "enPage": 1, "enBbox": [1, 2, 3, 4], "esPage": 2, "esBbox": [1, 2, 3, 4],
                "confirmedBy": CONFIRMER, "note": NOTE, "associatedBy": "system", "acknowledged": ["X"], "futureInternalField": "anything"}
    before = copy.deepcopy(internal)
    projected = worker_source(internal)
    assert internal == before and projected is not internal  # never mutated, never returned as is
    assert "confirmedBy" not in projected and "note" not in projected and "futureInternalField" not in projected and projected["labelFileId"] == "L"
    assert source_problems(projected, "OFFICIAL_LABEL") == [] and source_problems({**projected, "note": "x"}, "OFFICIAL_LABEL") != []
    with pytest.raises(ProjectionError):
        worker_source({"kind": "SOMETHING_NEW", "x": 1})
    with pytest.raises(ProjectionError):
        worker_source({"kind": "OFFICIAL_LABEL", "labelFileId": "L"})
    assert worker_source({"kind": "HUMAN", "author": AUTHOR, "review": {"note": NOTE}, "esSha256": "a" * 64}) == {"kind": "HUMAN", "esSha256": "a" * 64}


def test_a_prohibited_key_nested_inside_an_allowlisted_value_is_refused() -> None:
    """The allowlist is by key at the top of `source`, so a nested object under an allowed key must be scanned too."""
    with pytest.raises(ProjectionError, match="prohibited key"):
        worker_source({"kind": "GUIDE_EXACT", "entryRefs": ["E1"], "guards": {"x": [{"note": NOTE}]}})
    assert worker_source({"kind": "GUIDE_EXACT", "entryRefs": ["E1"], "guards": {"x": [{"name": "ok"}]}})["guards"] == {"x": [{"name": "ok"}]}


def test_the_builder_refuses_a_record_whose_internal_provenance_is_not_proven(monkeypatch: pytest.MonkeyPatch) -> None:
    """DEC-036 moved the approval proof from the worker package to the internal record: an unproven record must stop the build, not be projected."""
    import ev_pipeline.translate.build as builder
    from test_translate_build import ex_one
    from test_translate_build import package as build_package_for
    from test_translate_gate import human, official

    ex = ex_one()
    monkeypatch.setattr(builder, "build_records", lambda *a, **k: [human(author="u1", approvers=("u1",))])
    with pytest.raises(ValueError, match="SEPARATION_OF_DUTIES"):
        build_package_for(ex)
    unconfirmed = official()
    unconfirmed.source.pop("confirmedBy")
    monkeypatch.setattr(builder, "build_records", lambda *a, **k: [unconfirmed])
    with pytest.raises(ValueError, match="OFFICIAL_CONFIRMATION"):
        build_package_for(ex)
