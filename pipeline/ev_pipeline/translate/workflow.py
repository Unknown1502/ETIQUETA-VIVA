"""Human-reviewed translation workflow (SAFE-002, DEC-019). Pure state machine; persistence and authentication live in the review service.

A translation becomes HUMAN_REVIEWED only when
  * a person with the `translator` role submitted it,
  * a DIFFERENT person with the `approver` role approved it (separation of duties; `REQUIRED_APPROVERS` distinct approvers),
  * no hard check failed (changed quantity/unit/comparator, empty text, text left in English, unfilled placeholder),
  * it is still bound to the exact label file hash and English text the reviewers saw.
Negation polarity differences are warnings: the approver must acknowledge them explicitly, and the acknowledgement is recorded.
Nothing here writes Spanish. It records what people wrote and who approved it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

from ev_pipeline.match.normalize import es_neg_count, neg_count
from ev_pipeline.match.quantities import compare
from ev_pipeline.translate.records import Provenance, RecordInvariantError, TranslationRecord, text_sha

REQUIRED_APPROVERS = 1  # distinct from the author, so two people in total
State = Literal["SUBMITTED", "APPROVED", "REJECTED", "DISAGREEMENT", "STALE", "SUPERSEDED"]
# Marker words are matched in UPPERCASE only: the Spanish word "todo" ("all", "whole") is ordinary text, not a placeholder.
PLACEHOLDER = re.compile(r"\{\{|\}\}|\[\[|\]\]|\b(?:TODO|TBD|XXX|FIXME)\b|(?i:lorem ipsum)")


class WorkflowError(PermissionError):
    pass


@dataclass(frozen=True)
class Actor:
    actor_id: str
    roles: frozenset[str]


@dataclass(frozen=True)
class Problem:
    code: str
    severity: Literal["HARD", "WARN"]
    detail: str


@dataclass
class Submission:
    submission_id: str
    statement_id: str
    label_file_id: str
    label_sha256: str
    en_text: str
    es_text: str
    author: str
    created_at: str
    state: State = "SUBMITTED"
    problems: list[Problem] = field(default_factory=list)
    approvals: list[dict[str, Any]] = field(default_factory=list)
    rejection: dict[str, Any] | None = None
    request_id: str | None = None
    assigned_reviewer: str | None = None
    translator_qualification: str | None = None
    reviewer_qualification: str | None = None
    review: dict[str, Any] | None = None
    adjudication: dict[str, Any] | None = None

    @property
    def en_sha256(self) -> str:
        return text_sha(self.en_text)

    @property
    def es_sha256(self) -> str:
        return text_sha(self.es_text)


def check_translation(en: str, es: str) -> list[Problem]:
    """Automatic checks on a proposed translation. HARD problems can never be overridden."""
    out: list[Problem] = []
    if not es.strip():
        return [Problem("EMPTY", "HARD", "the translation is empty")]
    if PLACEHOLDER.search(es):
        out.append(Problem("PLACEHOLDER", "HARD", "the translation contains an unfilled placeholder"))
    if re.sub(r"\W+", " ", es).strip().casefold() == re.sub(r"\W+", " ", en).strip().casefold():
        out.append(Problem("UNTRANSLATED", "HARD", "the Spanish text is identical to the English text"))
    for d in compare(en, es):
        out.append(Problem(f"QUANTITY_{d.kind}", "HARD", d.detail))
    en_neg = sum(neg_count(en).values())
    es_neg = es_neg_count(es)
    if en_neg > 0 and es_neg == 0:
        out.append(Problem("NEGATION_LOST", "WARN", "the English text has a negation and the Spanish text has none"))
    if en_neg == 0 and es_neg > 0:
        out.append(Problem("NEGATION_ADDED", "WARN", "the Spanish text has a negation and the English text has none"))
    return out


def submit(submission_id: str, actor: Actor, prov: Provenance, en_text: str, es_text: str, now: str, *,
           request_id: str | None = None, assigned_reviewer: str | None = None,
           translator_qualification: str | None = None, reviewer_qualification: str | None = None) -> Submission:
    if "translator" not in actor.roles:
        raise WorkflowError("only a translator can submit a translation")
    if request_id is not None and (not assigned_reviewer or not translator_qualification or not reviewer_qualification):
        raise WorkflowError("an assigned request needs translator and reviewer qualification records")
    sub = Submission(submission_id, prov.statement_id, prov.label_file_id, prov.label_sha256, en_text, es_text.strip(), actor.actor_id, now,
                     request_id=request_id, assigned_reviewer=assigned_reviewer, translator_qualification=translator_qualification,
                     reviewer_qualification=reviewer_qualification)
    sub.problems = check_translation(en_text, sub.es_text)
    return sub


def _open(sub: Submission) -> None:
    if sub.state != "SUBMITTED":
        raise WorkflowError(f"submission is {sub.state}, not awaiting review")


def approve(sub: Submission, actor: Actor, now: str, *, current_label_sha256: str, current_en_sha256: str,
            ack_warnings: bool = False, note: str = "") -> Submission:
    _open(sub)
    if "approver" not in actor.roles:
        raise WorkflowError("only an approver can approve")
    if actor.actor_id == sub.author:
        raise WorkflowError("separation of duties: the author cannot approve their own translation")
    if sub.request_id is not None:
        if actor.actor_id != sub.assigned_reviewer:
            raise WorkflowError("only the independently assigned reviewer can approve this request")
        if not sub.translator_qualification or not sub.reviewer_qualification:
            raise WorkflowError("translator/reviewer qualification evidence is missing")
    if any(a["actor"] == actor.actor_id for a in sub.approvals):
        raise WorkflowError("this approver has already approved")
    if current_label_sha256 != sub.label_sha256 or current_en_sha256 != sub.en_sha256:
        sub.state = "STALE"
        raise WorkflowError("the label version or the English text changed since submission; the submission is now STALE")
    hard = [p for p in sub.problems if p.severity == "HARD"]
    if hard:
        raise WorkflowError("hard check failed: " + "; ".join(f"{p.code}: {p.detail}" for p in hard))
    warns = [p for p in sub.problems if p.severity == "WARN"]
    if warns and not (ack_warnings and note.strip()):
        raise WorkflowError("warnings need an explicit acknowledgement with a written note: " + "; ".join(p.code for p in warns))
    review = {"actor": actor.actor_id, "at": now, "decision": "APPROVE", "acknowledged": [p.code for p in warns] if warns else [],
              "note": note.strip(), "qualification": sub.reviewer_qualification}
    sub.approvals.append(review)
    sub.review = review
    if len(sub.approvals) >= REQUIRED_APPROVERS:
        sub.state = "APPROVED"
    return sub


def reject(sub: Submission, actor: Actor, now: str, reason: str) -> Submission:
    _open(sub)
    if "approver" not in actor.roles:
        raise WorkflowError("only an approver can reject")
    if sub.request_id is not None and actor.actor_id != sub.assigned_reviewer:
        raise WorkflowError("only the independently assigned reviewer can reject this request")
    if not reason.strip():
        raise WorkflowError("a rejection needs a written reason")
    sub.state = "REJECTED"
    sub.rejection = {"actor": actor.actor_id, "at": now, "reason": reason.strip()}
    return sub


def disagree(sub: Submission, actor: Actor, now: str, reviewer_text: str, note: str) -> Submission:
    _open(sub)
    if "approver" not in actor.roles or (sub.request_id is not None and actor.actor_id != sub.assigned_reviewer):
        raise WorkflowError("only the independently assigned reviewer can record a disagreement")
    if actor.actor_id == sub.author:
        raise WorkflowError("separation of duties: the author cannot review their own translation")
    if not reviewer_text.strip() or reviewer_text.strip() == sub.es_text:
        raise WorkflowError("a disagreement needs a distinct reviewer translation")
    problems = check_translation(sub.en_text, reviewer_text.strip())
    hard = [p for p in problems if p.severity == "HARD"]
    if hard:
        raise WorkflowError("reviewer alternative failed a hard check: " + "; ".join(p.code for p in hard))
    if not note.strip():
        raise WorkflowError("a disagreement needs a written explanation")
    sub.state = "DISAGREEMENT"
    sub.review = {"actor": actor.actor_id, "at": now, "decision": "DISAGREE", "reviewerText": reviewer_text.strip(),
                  "reviewerEsSha256": text_sha(reviewer_text.strip()), "qualification": sub.reviewer_qualification, "note": note.strip()}
    return sub


def adjudicate(sub: Submission, actor: Actor, now: str, *, selection: Literal["TRANSLATOR", "REVIEWER", "REJECT"],
               qualification: str, note: str) -> Submission:
    if sub.state != "DISAGREEMENT" or sub.review is None:
        raise WorkflowError("only a recorded disagreement can be adjudicated")
    if "adjudicator" not in actor.roles:
        raise WorkflowError("only an adjudicator can decide a disagreement")
    if actor.actor_id in {sub.author, sub.review.get("actor")}:
        raise WorkflowError("the adjudicator must be distinct from translator and reviewer")
    if not qualification or not note.strip():
        raise WorkflowError("adjudication needs qualification evidence and a written reason")
    if selection == "REJECT":
        sub.state = "REJECTED"
        sub.rejection = {"actor": actor.actor_id, "at": now, "reason": note.strip(), "kind": "ADJUDICATION"}
    else:
        if selection == "REVIEWER":
            sub.es_text = str(sub.review["reviewerText"])
            sub.problems = check_translation(sub.en_text, sub.es_text)
        sub.state = "APPROVED"
        sub.approvals.append({"actor": actor.actor_id, "at": now, "decision": "ADJUDICATE_APPROVE", "acknowledged": [],
                              "note": note.strip(), "qualification": qualification})
    sub.adjudication = {"actor": actor.actor_id, "at": now, "selection": selection, "qualification": qualification, "note": note.strip()}
    return sub


def supersede(old: Submission, new: Submission) -> None:
    if old.state in ("SUBMITTED", "APPROVED", "DISAGREEMENT") and old.statement_id == new.statement_id:
        old.state = "SUPERSEDED"


def revalidate(sub: Submission, current_label_sha256: str, current_en_sha256: str) -> Submission:
    """Called when a label is republished: an approval for a different label file or different English text is STALE."""
    if sub.state in ("SUBMITTED", "APPROVED", "DISAGREEMENT") and (sub.label_sha256 != current_label_sha256 or sub.en_sha256 != current_en_sha256):
        sub.state = "STALE"
    return sub


def apply_to_record(rec: TranslationRecord, sub: Submission | None) -> TranslationRecord:
    """The record to publish for `rec`'s statement given the latest submission. Fail closed on any mismatch."""
    prov: Provenance = rec.provenance
    base = dict(statement_id=rec.statement_id, section_id=rec.section_id, route=rec.route, en_text=rec.en_text, provenance=prov,
                synthetic=rec.synthetic, covers=list(rec.covers))
    if sub is None:
        return rec
    stale = sub.label_sha256 != prov.label_sha256 or sub.en_sha256 != rec.en_sha256 or sub.statement_id != rec.statement_id
    if sub.state == "APPROVED" and not stale:
        if len(sub.approvals) < REQUIRED_APPROVERS or any(a["actor"] == sub.author for a in sub.approvals):
            raise RecordInvariantError("approved submission violates separation of duties")
        src = {"kind": "HUMAN", "submissionId": sub.submission_id, "requestId": sub.request_id, "author": sub.author,
               "translatorQualification": sub.translator_qualification, "reviewer": sub.assigned_reviewer,
               "reviewerQualification": sub.reviewer_qualification, "review": sub.review, "adjudication": sub.adjudication,
               "esSha256": sub.es_sha256, "approvers": [a["actor"] for a in sub.approvals], "approvedAt": sub.approvals[-1]["at"],
               "acknowledged": sorted({c for a in sub.approvals for c in a["acknowledged"]})}
        return TranslationRecord(**base, status="HUMAN_REVIEWED", es_text=sub.es_text, source=src, approvals=list(sub.approvals))  # type: ignore[arg-type]
    if sub.state in ("SUBMITTED", "APPROVED", "DISAGREEMENT", "STALE") and (stale or sub.state == "STALE"):
        return TranslationRecord(**base, status="STALE_VERSION", reasons=["submitted or approved for a different label file or different English text"])  # type: ignore[arg-type]
    if sub.state == "REJECTED":
        return TranslationRecord(**base, status="REJECTED", reasons=[f"rejected: {sub.rejection['reason']}" if sub.rejection else "rejected"])  # type: ignore[arg-type]
    if sub.state in ("SUBMITTED", "DISAGREEMENT") and not stale:
        cand = {"origin": "HUMAN_SUBMISSION", "submissionId": sub.submission_id, "requestId": sub.request_id, "es_text": sub.es_text,
                "reviewState": sub.state, "review": sub.review, "problems": [p.code for p in sub.problems]}
        reason = "awaiting adjudication by a distinct authorized person" if sub.state == "DISAGREEMENT" else "awaiting approval by the assigned independent reviewer"
        return TranslationRecord(**base, status="PENDING_REVIEW", candidate=cand, reasons=[reason])  # type: ignore[arg-type]
    return rec
