"""Internal and restricted-audit projections of the review service (DEC-036). The worker projection lives in
`ev_pipeline.translate.worker_projection` and is what `TranslationRecord.published()` returns.

Three representations of one statement, each with its own authorization boundary:

* WorkerPublishedProjection: allowlisted, no identity, no private review record. Built by `published()`. Safe for every statements reader.
* InternalReviewProjection: what a person who took part in a review (the assigned reviewer, an adjudicator for a dispute) or an auditor may read
  of a submission or of an eligible statement's internal record, under the blind-review rules below. It is never a worker-facing object.
* RestrictedAuditProjection: the complete historical record for an auditor (explicit `auditor` role; `admin` does not qualify).

Blind review (D-08, N1): ONE place decides what a session may read of a submission, and every response that can carry one goes through it:
GET /api/submissions, the statements view and its export, and the submit, decision and adjudicate responses.

Released = the review is no longer blind: an adjudication is recorded, or the submission reached a final APPROVED or REJECTED decision.
Before release only these may read review content (the reviewer's alternative text, note and identity): the assigned reviewer, an adjudicator
(for a disagreement) and an auditor. The author sees their own translation, never the review content, whatever other roles they hold.
Release does not publish anything to every role: what a statement shows to workers and to roles without review access is the worker projection.
"""

from __future__ import annotations

from typing import Any

from ev_service.security import Session

REVIEWER_CLASS = frozenset({"approver", "adjudicator", "auditor"})
RELEASED_STATES = ("APPROVED", "REJECTED")


def submission_released(view: dict[str, Any]) -> bool:
    return view["adjudication"] is not None or view["state"] in RELEASED_STATES


def author_view(view: dict[str, Any]) -> dict[str, Any]:
    """The author's own submission: the reviewer's alternative text is withheld until an adjudication is recorded; reviewer identity, qualification and
    notes are withheld until the submission is released."""
    out = dict(view)
    review = view["review"]
    if view["adjudication"] is None and review is not None:
        out["review"] = {k: v for k, v in review.items() if k not in ("reviewerText", "reviewerEsSha256")}
    if not submission_released(view):
        out["assignedReviewer"] = None
        out["reviewerQualification"] = None
        out["review"] = None if review is None else {"decision": review.get("decision"), "at": review.get("at")}
        out["approvals"] = []
    return out


def project_submission(view: dict[str, Any], sess: Session) -> dict[str, Any] | None:
    """What `sess` may read of one submission view, or None. The author rule wins over every other role the account holds."""
    me, roles = sess.user.username.casefold(), sess.user.roles
    if view["author"].casefold() == me:
        return author_view(view)
    if "auditor" in roles:
        return view
    as_reviewer = "approver" in roles and (view["assignedReviewer"] or "").casefold() == me
    as_adjudicator = "adjudicator" in roles and (view["state"] == "DISAGREEMENT" or view["adjudication"] is not None)
    return view if (as_reviewer or as_adjudicator) else None


def can_read_internal_record(kind: str, sess: Session, submission_view: dict[str, Any] | None) -> bool:
    """May `sess` read the INTERNAL record (the unprojected source and approvals) of an eligible statement?

    * OFFICIAL_LABEL: the confirmation belongs to the reviewer class (approver, adjudicator, auditor), as the official-pairs route already does.
    * HUMAN: only a session that may read the submission AND is not its author: the assigned reviewer, an adjudicator, an auditor. The author reads
      their own submission through `/api/submissions` under the author rule, never through the internal record.
    * every other kind carries no internal record.
    """
    if not (sess.user.roles & REVIEWER_CLASS):
        return False
    if kind == "OFFICIAL_LABEL":
        return True
    if kind == "HUMAN":
        if submission_view is None or submission_view["author"].casefold() == sess.user.username.casefold():
            return False
        return project_submission(submission_view, sess) is not None
    return False


def internal_record(source: dict[str, Any], approvals: list[dict[str, Any]]) -> dict[str, Any]:
    """The InternalReviewProjection of an eligible statement. Callers must have passed `can_read_internal_record`."""
    return {"source": source, "approvals": approvals}


def audit_statement(record_id: str, en: str, status: str, es: str | None, worker_source: dict[str, Any] | None, internal_source: dict[str, Any] | None,
                    approvals: list[dict[str, Any]], candidate: dict[str, Any] | None, reasons: list[str],
                    submissions: list[dict[str, Any]]) -> dict[str, Any]:
    """The RestrictedAuditProjection of one statement: what workers get next to what was recorded internally, plus every submission for it."""
    return {"id": record_id, "en": en, "status": status, "es": es, "workerSource": worker_source, "internalSource": internal_source, "approvals": approvals,
            "candidate": candidate, "reasons": reasons, "submissions": submissions}
