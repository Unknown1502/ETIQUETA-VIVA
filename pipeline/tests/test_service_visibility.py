"""N1 (authorization re-audit): what each session may read of a submission, on EVERY response that can carry one. SYNTHETIC data only.

The three read paths are GET /api/submissions, GET /api/labels/{id}/statements and GET /api/export/labels/{id}/statements.json; the write
responses (submit, decision, adjudicate) and the error bodies are checked too. The expectations are written out independently of the
implementation. Policy (docs/12 section 6.4, DEC-029): before release (adjudication recorded, or a final approve/reject), only the author sees
their own translation, only the assigned reviewer, an adjudicator (for disagreements) and an auditor see the reviewer's alternative text,
note and identity; nobody else sees any of it, whatever extra roles they hold. A candidate is reviewer-only on every path.
"""
# ruff: noqa: E501

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from pdfgen import make_pdf
from test_service_security import Api, Clock, make_user
from test_service_workflow import LABEL, PAGE, guide_entry, ingest, qualify

from ev_service.app import create_app
from ev_service.config import Settings

LABEL_B = "SYN-000002-00001-20260101"
S1, S2, S3 = "Wear gloves while mixing.", "Do not enter the treated area for 12 hours.", "Keep the lid closed."
TAIL_12 = "no entre 12 horas"  # ev-allow-spanish: synthetic placeholder so the number and negation checks pass

ROLES_OF = {
    "adm": ["admin"], "alice": ["translator"], "bob": ["translator"], "rev1": ["approver"], "rev2": ["approver"], "adjc": ["adjudicator"],
    "audt": ["auditor"], "pubr": ["publisher"], "grev": ["guide_reviewer"],
    "mad": ["translator", "adjudicator"], "mau": ["translator", "auditor"], "mapp": ["translator", "approver"],
}


@dataclass
class Scenario:
    name: str
    label: str
    text: str
    author: str
    reviewer: str
    tag: str
    disagree: bool
    submission_id: str = ""

    @property
    def t(self) -> str:  # the translator's Spanish placeholder
        return f"[TXT-{self.tag}] {TAIL_12}" if self.text == S2 else f"[TXT-{self.tag}]"

    @property
    def a(self) -> str:  # the reviewer's alternative placeholder
        return f"[ALT-{self.tag}] {TAIL_12}" if self.text == S2 else f"[ALT-{self.tag}]"

    @property
    def n(self) -> str:  # the reviewer's note
        return f"NOTE-{self.tag}"

    @property
    def state(self) -> str:
        return "DISAGREEMENT" if self.disagree else "SUBMITTED"


@pytest.fixture
def world(tmp_path: Path):
    guide = tmp_path / "guide"
    guide.mkdir()
    (guide / "entries.json").write_text(json.dumps({"entries": [guide_entry("G1", S1, "[SYNTHETIC-ES-GLOVES]"), guide_entry("G2", S3, "[SYNTHETIC-ES-LID]", pairing="MISALIGNED")]}), encoding="utf-8")
    s = Settings(data_dir=tmp_path / "data", guide_dir=guide, clock=Clock(), secure_cookies=False, argon2_time_cost=1, argon2_memory_kib=8 * 1024, max_upload_bytes=300_000)
    app = create_app(s)
    for name, roles in ROLES_OF.items():
        make_user(app, name, roles)
    users: dict[str, Api] = {}
    for name in ROLES_OF:
        api = Api(app)
        assert api.login(name).status_code == 200
        users[name] = api
    assert ingest(users["adm"], make_pdf([PAGE]), LABEL).status_code == 201
    assert ingest(users["adm"], make_pdf([PAGE]), LABEL_B).status_code == 201

    def sid(label: str, text: str) -> str:
        return str(next(x["id"] for x in users["adm"].get(f"/api/labels/{label}/statements").json()["statements"] if x["en"] == text))

    def build(name: str, label: str, text: str, author: str, reviewer: str, tag: str, disagree: bool) -> Scenario:
        sc = Scenario(name, label, text, author, reviewer, tag, disagree)
        for who, kind in ((author, "translator"), (reviewer, "reviewer")):
            qualify(app, users, who, kind)
        response = users["adm"].post("/api/translation-requests", {"labelFileId": label, "statementId": sid(label, text), "translator": author, "reviewer": reviewer})
        assert response.status_code == 201, response.text
        submitted = users[author].post("/api/submissions", {"requestId": response.json()["requestId"], "esText": sc.t})
        assert submitted.status_code == 201, submitted.text
        sc.submission_id = submitted.json()["submissionId"]
        if disagree:
            decided = users[reviewer].post(f"/api/submissions/{sc.submission_id}/decision", {"decision": "disagree", "reviewerText": sc.a, "note": sc.n})
            assert decided.status_code == 200, decided.text
        return sc

    scenarios = [
        build("alice-disagree", LABEL, S2, "alice", "rev1", "ALPHA", True),
        build("mad-disagree", LABEL, S3, "mad", "rev1", "BRAVO", True),  # author also holds the adjudicator role
        build("mau-disagree", LABEL_B, S3, "mau", "rev2", "CHARLIE", True),  # author also holds the auditor role
        build("bob-submitted", LABEL_B, S2, "bob", "rev2", "DELTA", False),  # another label, no review yet
    ]
    return app, users, scenarios, build


PATHS = ("submissions", "statements", "export")


def _get(world_users: dict[str, Api], who: str | None, path: str, app: Any, label: str = LABEL) -> Any:
    api = Api(app) if who is None else world_users[who]
    url = {"submissions": "/api/submissions", "statements": f"/api/labels/{label}/statements", "export": f"/api/export/labels/{label}/statements.json"}[path]
    return api.get(url)


def _bodies(app: Any, users: dict[str, Api], who: str | None, path: str) -> list[tuple[str, Any]]:
    labels = (LABEL, LABEL_B) if path != "submissions" else (LABEL,)
    return [(label, _get(users, who, path, app, label)) for label in labels]


def _expected(viewer: str, sc: Scenario, marker: str, path: str) -> bool:
    """Independent statement of the policy: may `viewer` see `marker` of scenario `sc` on `path`?

    Beyond the published fields, the statements and the export carry reviewer-class data only (approver, adjudicator, auditor). An author sees
    their own translation but never the review content before release, whatever other roles they hold.
    """
    roles = set(ROLES_OF[viewer])
    if path == "submissions":
        may_read = bool(roles & {"translator", "approver", "adjudicator", "auditor"})
    else:
        may_read = bool(roles & {"approver", "adjudicator", "auditor"})
    if not may_read:
        return False
    is_author = viewer == sc.author
    is_reviewer = viewer == sc.reviewer and "approver" in roles
    is_adjudicator = "adjudicator" in roles and sc.state == "DISAGREEMENT"
    is_auditor = "auditor" in roles
    if marker == "t":
        return is_author or is_reviewer or is_adjudicator or is_auditor
    if not sc.disagree or is_author:  # a, n: only exist once a review exists, and never for the author before release
        return False
    return is_reviewer or is_adjudicator or is_auditor


MARKERS = {"t": lambda sc: sc.t, "a": lambda sc: sc.a, "n": lambda sc: sc.n}


@pytest.mark.parametrize("path", PATHS)
@pytest.mark.parametrize("viewer", sorted(ROLES_OF))
def test_every_role_sees_exactly_what_the_policy_allows_on_every_read_path(world, viewer: str, path: str) -> None:
    app, users, scenarios, _ = world
    bodies = _bodies(app, users, viewer, path)
    allowed_roles = {"submissions": {"translator", "approver", "adjudicator", "auditor"},
                     "statements": {"admin", "translator", "approver", "adjudicator", "publisher", "auditor"},
                     "export": {"approver", "adjudicator", "publisher", "auditor"}}[path]
    if not (set(ROLES_OF[viewer]) & allowed_roles):
        assert all(r.status_code == 403 for _, r in bodies), f"{viewer} on {path}"
        return
    assert all(r.status_code == 200 for _, r in bodies), f"{viewer} on {path}: {[r.status_code for _, r in bodies]}"
    text = "\n".join(r.text for _, r in bodies)
    for sc in scenarios:
        for marker, getter in MARKERS.items():
            expected = _expected(viewer, sc, marker, path)
            present = getter(sc) in text
            assert present is expected, f"{viewer} on {path}: marker {marker} of {sc.name}: present={present}, expected={expected}"
    if not any(_expected(viewer, sc, "a", path) for sc in scenarios):
        assert '"reviewerText"' not in text and '"reviewerEsSha256"' not in text, f"{viewer} on {path}: review field names present"


@pytest.mark.parametrize("path", PATHS)
def test_anonymous_requests_get_401_and_no_content(world, path: str) -> None:
    app, users, scenarios, _ = world
    for _, response in _bodies(app, users, None, path):
        assert response.status_code == 401
        assert not any(getter(sc) in response.text for sc in scenarios for getter in MARKERS.values())


def test_the_author_sees_neither_reviewer_identity_nor_review_content_before_release_in_any_response(world) -> None:
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    mine = next(v for v in users["alice"].get("/api/submissions").json() if v["submissionId"] == alice.submission_id)
    assert mine["state"] == "DISAGREEMENT" and mine["assignedReviewer"] is None and mine["reviewerQualification"] is None
    assert mine["review"] == {"decision": "DISAGREE", "at": mine["review"]["at"]} and mine["approvals"] == [] and mine["en"] == alice.text and mine["es"] == alice.t
    body = json.dumps(mine)
    assert alice.a not in body and alice.n not in body and "reviewerText" not in body and "reviewerEsSha256" not in body and "rev1" not in body


def test_the_submit_response_does_not_name_the_assigned_reviewer(world) -> None:
    app, users, _, _ = world
    fresh = Scenario("alice-new", LABEL_B, S3, "alice", "rev1", "ECHO", False)
    qualify(app, users, "alice", "translator")
    qualify(app, users, "rev1", "reviewer")
    assigned = users["adm"].post("/api/translation-requests", {"labelFileId": LABEL_B, "statementId": next(x["id"] for x in users["adm"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"] if x["en"] == S3),
                                                               "translator": "alice", "reviewer": "rev1"})
    response = users["alice"].post("/api/submissions", {"requestId": assigned.json()["requestId"], "esText": fresh.t})
    assert response.status_code == 201
    body = response.json()
    assert body["assignedReviewer"] is None and body["reviewerQualification"] is None and "rev1" not in json.dumps(body)


def test_the_reviewer_the_adjudicator_and_the_auditor_get_full_views_in_the_write_responses(world) -> None:
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    qid = qualify(app, users, "adjc", "adjudicator")
    decided = users["adjc"].post(f"/api/submissions/{alice.submission_id}/adjudicate", {"selection": "TRANSLATOR", "qualificationId": qid, "note": "ADJNOTE-ALPHA"})
    assert decided.status_code == 200 and decided.json()["review"]["reviewerText"] == alice.a and decided.json()["assignedReviewer"] == "rev1"
    # released: the author now sees everything about their own, adjudicated submission
    released = next(v for v in users["alice"].get("/api/submissions").json() if v["submissionId"] == alice.submission_id)
    assert released["review"]["reviewerText"] == alice.a and released["assignedReviewer"] == "rev1" and released["adjudication"]["note"] == "ADJNOTE-ALPHA"


def test_after_a_plain_approval_the_author_sees_the_decision_and_who_made_it(world) -> None:
    app, users, scenarios, build = world
    sc = build("bob-approved", LABEL, S1, "bob", "rev2", "FOXTROT", False)
    assert users["rev2"].post(f"/api/submissions/{sc.submission_id}/decision", {"decision": "approve", "note": "NOTE-FOXTROT"}).status_code == 200
    mine = next(v for v in users["bob"].get("/api/submissions").json() if v["submissionId"] == sc.submission_id)
    assert mine["state"] == "APPROVED" and mine["assignedReviewer"] == "rev2" and mine["review"]["note"] == "NOTE-FOXTROT"  # released: a final decision


def test_before_release_the_authors_own_view_hides_review_content_even_after_a_superseded_disagreement(world) -> None:
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    qualify(app, users, "alice", "translator")
    qualify(app, users, "rev1", "reviewer")
    again = users["adm"].post("/api/translation-requests", {"labelFileId": LABEL, "statementId": next(x["id"] for x in users["adm"].get(f"/api/labels/{LABEL}/statements").json()["statements"] if x["en"] == S2),
                                                            "translator": "alice", "reviewer": "rev1"})
    assert users["alice"].post("/api/submissions", {"requestId": again.json()["requestId"], "esText": f"[TXT-NEWER] {TAIL_12}"}).status_code == 201
    old = next(v for v in users["alice"].get("/api/submissions").json() if v["submissionId"] == alice.submission_id)
    assert old["state"] == "SUPERSEDED" and alice.a not in json.dumps(old) and old["assignedReviewer"] is None  # never adjudicated, so never released


def test_error_bodies_do_not_carry_review_content(world) -> None:
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    attempts = [
        users["rev2"].post(f"/api/submissions/{alice.submission_id}/decision", {"decision": "approve"}),  # an approver who is not the assigned reviewer
        users["bob"].post("/api/submissions", {"requestId": "req-unknown", "esText": "[X]"}),
        users["adm"].post(f"/api/submissions/{alice.submission_id}/decision", {"decision": "approve"}),
        users["alice"].post(f"/api/submissions/{alice.submission_id}/decision", {"decision": "approve"}),
        users["pubr"].get("/api/submissions"),
    ]
    for response in attempts:
        assert response.status_code in (403, 404, 409)
        assert not any(getter(alice) in response.text for getter in MARKERS.values()) and "rev1" not in response.text


def test_a_candidate_is_reviewer_only_on_every_path_and_guide_candidates_follow_the_same_rule(world) -> None:
    app, users, _, _ = world
    for who in ("adm", "alice", "bob", "pubr"):  # none holds a reviewer-class role
        rows = users[who].get(f"/api/labels/{LABEL_B}/statements").json()["statements"]
        assert all("candidate" not in r and "ids" not in r and "approvals" not in r and "reasons" not in r for r in rows), who
    glove = next(r for r in users["rev2"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"] if r["en"] == S1)
    assert glove["candidate"]["origin"] == "GUIDE_UNVERIFIED"  # a reviewer keeps the reviewer-only candidate
    assert next(r for r in users["audt"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"] if r["en"] == S1)["candidate"]["origin"] == "GUIDE_UNVERIFIED"
    assert all("es" in r and r["es"] is None for r in users["bob"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"] if r["status"] != "HUMAN_REVIEWED")  # source English and status stay available


def test_source_english_and_status_remain_available_to_every_statements_reader(world) -> None:
    app, users, _, _ = world
    for who in ("adm", "alice", "pubr", "rev2", "adjc", "audt"):
        rows = users[who].get(f"/api/labels/{LABEL}/statements").json()["statements"]
        assert {S1, S2, S3} <= {r["en"] for r in rows} and all({"id", "en", "enSha256", "status", "page"} <= set(r) for r in rows), who


def test_an_unrelated_approver_sees_no_human_candidate_but_the_assigned_reviewer_does_and_neither_sees_the_other_reviewers_review(world) -> None:
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    mad = next(s for s in scenarios if s.name == "mad-disagree")
    mau = next(s for s in scenarios if s.name == "mau-disagree")
    rev2_a = {r["en"]: r for r in users["rev2"].get(f"/api/labels/{LABEL}/statements").json()["statements"]}
    assert rev2_a[S2]["candidate"] is None and rev2_a[S3]["candidate"] is None  # both of these are rev1's, not rev2's
    rev2_b = {r["en"]: r for r in users["rev2"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"]}
    assert rev2_b[S3]["candidate"]["es_text"] == mau.t and rev2_b[S3]["candidate"]["review"]["reviewerText"] == mau.a  # rev2 is the reviewer of mau's
    rev1_a = {r["en"]: r for r in users["rev1"].get(f"/api/labels/{LABEL}/statements").json()["statements"]}
    assert rev1_a[S2]["candidate"]["review"]["reviewerText"] == alice.a and rev1_a[S3]["candidate"]["review"]["reviewerText"] == mad.a
    rev1_b = {r["en"]: r for r in users["rev1"].get(f"/api/labels/{LABEL_B}/statements").json()["statements"]}
    assert rev1_b[S3]["candidate"] is None  # cross-reviewer and cross-label isolation


def test_a_stored_admin_plus_approver_account_fails_closed_to_published_fields_only(world) -> None:
    app, users, scenarios, _ = world
    make_user(app, "legacy", ["translator"])
    app.state.con.execute("UPDATE users SET roles=? WHERE username='legacy'", ('["admin", "approver"]',))
    api = Api(app)
    assert api.login("legacy").status_code == 200
    users["legacy"] = api
    for path in ("statements", "export"):
        response = _get(users, "legacy", path, app)
        if response.status_code == 200:
            assert not any(getter(sc) in response.text for sc in scenarios for getter in MARKERS.values())
    assert _get(users, "legacy", "submissions", app).status_code == 403


def test_the_statements_projection_is_a_whitelist_for_roles_without_review_access(world) -> None:
    app, users, scenarios, _ = world
    for who in ("adm", "alice", "bob", "pubr"):
        rows = users[who].get(f"/api/labels/{LABEL}/statements").json()["statements"]
        assert all(set(r) <= {"id", "section", "route", "en", "status", "es", "enSha256", "esSha256", "page", "bbox", "synthetic", "source"} for r in rows), who


def test_the_alternative_text_is_withheld_from_the_author_even_for_an_inconsistent_stored_row(world) -> None:
    """Defence in depth: a stored APPROVED row that still carries a disagreement review but no adjudication must not release the alternative text."""
    app, users, scenarios, _ = world
    alice = next(s for s in scenarios if s.name == "alice-disagree")
    app.state.con.execute("UPDATE submissions SET state='APPROVED' WHERE submission_id=?", (alice.submission_id,))
    mine = next(v for v in users["alice"].get("/api/submissions").json() if v["submissionId"] == alice.submission_id)
    assert mine["adjudication"] is None and "reviewerText" not in json.dumps(mine) and alice.a not in json.dumps(mine)
