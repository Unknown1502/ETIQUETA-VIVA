"""Translation record: one English label statement and what the product may say about it in Spanish (SAFE-001, SAFE-002).

The invariants are enforced at construction, so no code path can build a record that leaks Spanish:
  * `es_text` is set exactly when the status is eligible (see `status.ELIGIBLE`);
  * a candidate (unapproved Spanish, kept only for reviewers) can exist only on a NON-eligible record and is never published;
  * an eligible record names its source and its provenance.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ev_pipeline.translate.status import SOURCE_OF, require_known, spanish_allowed
from ev_pipeline.translate.worker_projection import worker_source
from ev_pipeline.util import sha256_text


class RecordInvariantError(ValueError):
    pass


def text_sha(s: str) -> str:
    return sha256_text(s)


@dataclass(frozen=True)
class Provenance:
    """Where the English statement sits in the exact label file it came from."""

    label_file_id: str
    label_sha256: str
    statement_id: str
    page: int
    bbox: tuple[float, float, float, float]
    lines: tuple[tuple[int, int, tuple[float, float, float, float]], ...] = ()


@dataclass
class TranslationRecord:
    statement_id: str
    section_id: str
    route: str | None
    en_text: str
    status: str
    provenance: Provenance
    es_text: str | None = None
    source: dict[str, Any] = field(default_factory=dict)  # kind + references; required when eligible
    reasons: list[str] = field(default_factory=list)
    candidate: dict[str, Any] | None = None  # reviewer-only; NEVER published
    approvals: list[dict[str, Any]] = field(default_factory=list)  # {role, actor, at, decision}
    synthetic: bool = False
    covers: list[str] = field(default_factory=list)  # every English statement id this record speaks for (a span or paragraph covers several)

    @property
    def ids(self) -> list[str]:
        return list(self.covers) or [self.statement_id]

    def __post_init__(self) -> None:
        require_known(self.status)
        eligible = spanish_allowed(self.status)
        if self.es_text is not None and not eligible:
            raise RecordInvariantError(f"{self.statement_id}: Spanish text attached to non-eligible status {self.status}")
        if eligible and not self.es_text:
            raise RecordInvariantError(f"{self.statement_id}: eligible status {self.status} without Spanish text")
        if self.candidate is not None and eligible:
            raise RecordInvariantError(f"{self.statement_id}: an eligible record must not carry an unapproved candidate")
        if eligible:
            if self.source.get("kind") != SOURCE_OF[self.status]:
                raise RecordInvariantError(f"{self.statement_id}: source.kind must be {SOURCE_OF[self.status]} for {self.status}")
            if not self.provenance.label_sha256 or not self.provenance.label_file_id:
                raise RecordInvariantError(f"{self.statement_id}: eligible record without label provenance")

    @property
    def en_sha256(self) -> str:
        return text_sha(self.en_text)

    @property
    def es_sha256(self) -> str | None:
        return text_sha(self.es_text) if self.es_text else None

    def published(self) -> dict[str, Any]:
        """The WorkerPublishedProjection (DEC-036). Contains Spanish only when the status is eligible; its `source` is built from an explicit
        allowlist (`worker_source`), never copied: no reviewer or author identity, qualification id, note, alternative text or adjudication."""
        out: dict[str, Any] = {
            "id": self.statement_id, "section": self.section_id, "route": self.route, "en": self.en_text,
            "status": self.status, "es": self.es_text if spanish_allowed(self.status) else None,
            "enSha256": self.en_sha256, "esSha256": self.es_sha256 if spanish_allowed(self.status) else None,
            "page": self.provenance.page, "bbox": list(self.provenance.bbox), "synthetic": self.synthetic,
        }
        if spanish_allowed(self.status):
            out["source"] = worker_source(self.source)
        return out
