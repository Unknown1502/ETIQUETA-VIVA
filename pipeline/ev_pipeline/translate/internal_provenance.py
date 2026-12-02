"""Internal provenance checks (DEC-036): the approval evidence that used to be demanded of the WORKER package.

A worker package no longer carries the reviewer, the author, qualification ids or the review record (`worker_projection`). The checks that those
fields made possible (separation of duties, a recorded independent review, a human who confirmed an official association) therefore run here,
on the INTERNAL record, when a package is built. A record that fails is never projected, so nothing eligible can reach a worker on the strength
of a source that was not first proven internally. These checks add to the existing gates; they relax none.
"""

from __future__ import annotations

from typing import Any

from ev_pipeline.translate.records import TranslationRecord
from ev_pipeline.translate.workflow import REQUIRED_APPROVERS


def internal_provenance_problems(record: TranslationRecord) -> list[str]:
    """Why an eligible record's INTERNAL source does not prove its approval (empty = proven). Non-human and non-official sources have no internal proof here."""
    src: dict[str, Any] = record.source
    where = record.statement_id
    problems: list[str] = []
    if record.status == "HUMAN_REVIEWED":
        approvers = src.get("approvers") or []
        if len(set(approvers)) < REQUIRED_APPROVERS or src.get("author") in approvers or not src.get("author"):
            problems.append(f"SEPARATION_OF_DUTIES [{where}] needs an author and at least one different approver")
        if not all((src.get("requestId"), src.get("translatorQualification"), src.get("reviewer"), src.get("reviewerQualification"), src.get("review"))):
            problems.append(f"HUMAN_PROVENANCE [{where}] assignment, qualification or independent review evidence is missing")
        review = src.get("review")
        if isinstance(review, dict) and review.get("decision") == "DISAGREE" and not src.get("adjudication"):
            problems.append(f"HUMAN_PROVENANCE [{where}] a recorded disagreement has no authorized adjudication")
    elif record.status == "VERIFIED_OFFICIAL_LABEL":
        if not src.get("confirmedBy") or src.get("confirmedBy") == src.get("associatedBy"):
            problems.append(f"OFFICIAL_CONFIRMATION [{where}] needs a human who confirmed the English-Spanish association, distinct from whoever proposed it")
    return problems
