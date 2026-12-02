"""Translation status taxonomy and the publish gate (SAFE-001, SAFE-002, DEC-019).

Spanish may reach a worker only through one of the three governed pathways in ADR-002 (label source, Guide, human review), each
ending in one of the four statuses in `ELIGIBLE`. Every other status carries NO Spanish text to workers; the worker sees the exact
I8 notice, with the reason as a separate display chip (DEC-024). Status names are unchanged; a rename is deferred (DEC-025). The gate is one pure function so that package building, package validation and the API all
ask the same question.

  VERIFIED_GUIDE_EXACT              English matches a human-verified EPA Guide entry exactly; the entry's Spanish is used verbatim
  VERIFIED_GUIDE_TEMPLATE           a human-verified template with typed slots, every slot filled from the label
  VERIFIED_OFFICIAL_LABEL  Spanish printed on the SAME registered label file, identity-checked, association confirmed by a person
  HUMAN_REVIEWED              translation authored by a person and approved by a different person
  PENDING_REVIEW              a candidate exists but nobody with authority has approved it (never shown to workers)
  AMBIGUOUS                   several sources disagree or several matches compete (never shown)
  UNAVAILABLE                 no governed source covers this statement (the worker sees the "no official translation" notice)
  REJECTED                    a reviewer rejected the candidate
  STALE_VERSION               content was approved for a different label version or source text than the one published
"""

from __future__ import annotations

from typing import Final, Literal

Status = Literal[
    "VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED",
    "PENDING_REVIEW", "AMBIGUOUS", "UNAVAILABLE", "REJECTED", "STALE_VERSION",
]
ALL_STATUSES: Final[tuple[str, ...]] = (
    "VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED",
    "PENDING_REVIEW", "AMBIGUOUS", "UNAVAILABLE", "REJECTED", "STALE_VERSION",
)
ELIGIBLE: Final[frozenset[str]] = frozenset({"VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED"})
SOURCE_OF: Final[dict[str, str]] = {
    "VERIFIED_GUIDE_EXACT": "GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE": "GUIDE_TEMPLATE",
    "VERIFIED_OFFICIAL_LABEL": "OFFICIAL_LABEL", "HUMAN_REVIEWED": "HUMAN",
}
UNMATCHED_NOTICE_EN: Final = "No official translation is available in this guide."  # documentation only; the worker UI string lives in i18n


def spanish_allowed(status: str) -> bool:
    """The publish gate. Unknown statuses are not eligible (fail closed)."""
    return status in ELIGIBLE


def require_known(status: str) -> str:
    if status not in ALL_STATUSES:
        raise ValueError(f"unknown translation status {status!r}")
    return status
