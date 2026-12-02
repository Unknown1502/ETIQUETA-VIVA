"""WorkerPublishedProjection (DEC-036): the ONLY way a statement's source reaches a worker-facing object.

A record's internal `source` (who reviewed, who confirmed, notes, qualification ids, the rejected alternative, the adjudication) is a
private review record. What a worker needs is the statement's source and version: the label, the document, its hash, the page and, for the
Guide, the entry. This module builds that object from an EXPLICIT ALLOWLIST, key by key. It never copies a source object, never passes
unknown keys through, and refuses nested prohibited keys, so a field added to an internal record later cannot reach a worker by accident.

It changes the shape of what is published, never whether a statement is eligible: eligibility stays in `status.spanish_allowed`, the
approval workflow, the G1 gate and `package.validate_package`. The Python and TypeScript validators enforce the same allowlist
(`app/src/lib/package.ts`, `WORKER_SOURCE_KEYS`); `tests/test_worker_privacy.py` and `app/tests-ts/worker-privacy.test.ts*` pin both.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

# Allowed keys of a worker-facing statement `source`, per source kind. Required keys are listed separately.
WORKER_SOURCE_KEYS: dict[str, frozenset[str]] = {
    "OFFICIAL_LABEL": frozenset({
        "kind", "productId", "labelFileId", "documentId", "documentVersionDate", "documentSha256", "documentBytes", "sourceUrl", "labelSha256",
        "extractionState", "extractionMethod", "enPage", "enBbox", "esPage", "esBbox", "statementIds", "esStatementIds", "alignment", "esSha256"}),
    # The label, document, page and evidence of a human-reviewed statement are the package `label` and the statement's own page/bbox/evidence.
    "HUMAN": frozenset({"kind", "esSha256"}),
    "GUIDE_EXACT": frozenset({"kind", "guide", "entryRefs", "guards", "esSha256", "statementIds"}),
    "GUIDE_TEMPLATE": frozenset({"kind", "guide", "entryRefs", "guards", "esSha256", "statementIds"}),
}
WORKER_SOURCE_REQUIRED: dict[str, frozenset[str]] = {
    "OFFICIAL_LABEL": frozenset({"kind", "productId", "labelFileId", "documentId", "documentVersionDate", "documentSha256", "documentBytes", "sourceUrl",
                                 "labelSha256", "extractionState", "extractionMethod", "enPage", "enBbox", "esPage", "esBbox"}),
    "HUMAN": frozenset({"kind"}),
    "GUIDE_EXACT": frozenset({"kind", "entryRefs"}),
    "GUIDE_TEMPLATE": frozenset({"kind"}),
}
# Keys of a worker-facing statement object (everything `TranslationRecord.published()` may emit, plus the N2 evidence block).
WORKER_STATEMENT_KEYS = frozenset({"id", "section", "route", "en", "status", "es", "enSha256", "esSha256", "page", "bbox", "synthetic", "source", "evidence"})

# Keys that must never appear anywhere inside a worker-facing statement, at any depth. Matched by exact key name.
PROHIBITED_KEYS = frozenset({
    "author", "reviewer", "assignedReviewer", "approvers", "actor", "confirmedBy", "confirmedAt", "approvedAt", "associatedBy", "verifiedBy",
    "note", "notes", "acknowledged", "review", "adjudication", "approvals", "rejection", "reviewerText", "reviewerEsSha256", "reviewerNotes",
    "translatorQualification", "reviewerQualification", "qualification", "qualificationId", "credentialReference",
    "requestId", "submissionId", "userId", "user_id", "accountId", "username", "internalNotes", "candidate", "problems", "es_text", "en_text"})


class ProjectionError(ValueError):
    """An internal object cannot be turned into a worker-safe one (unknown source kind, missing required key, prohibited key)."""


def find_prohibited(obj: Any, path: str = "$") -> list[tuple[str, str]]:
    """Every (path, key) in `obj`, at any depth, whose key is a prohibited worker key."""
    found: list[tuple[str, str]] = []
    if isinstance(obj, Mapping):
        for key, value in obj.items():
            if key in PROHIBITED_KEYS:
                found.append((f"{path}.{key}", str(key)))
            found += find_prohibited(value, f"{path}.{key}")
    elif isinstance(obj, (list, tuple)):
        for index, value in enumerate(obj):
            found += find_prohibited(value, f"{path}[{index}]")
    return found


def worker_source(internal: Mapping[str, Any]) -> dict[str, Any]:
    """The worker-facing source built from the allowlist. The internal object is only read, never returned or mutated."""
    kind = internal.get("kind")
    allowed = WORKER_SOURCE_KEYS.get(str(kind))
    if allowed is None:
        raise ProjectionError(f"unknown source kind {kind!r}: nothing about it may be published")
    out = {key: copy.deepcopy(internal[key]) for key in sorted(allowed) if key in internal}
    missing = sorted(WORKER_SOURCE_REQUIRED[str(kind)] - set(out))
    if missing:
        raise ProjectionError(f"{kind} source lacks required worker fields: {', '.join(missing)}")
    nested = find_prohibited(out)
    if nested:
        raise ProjectionError("prohibited key in a worker source: " + ", ".join(path for path, _ in nested))
    return out


def source_problems(source: Any, kind_expected: str | None = None) -> list[str]:
    """Why a worker-facing `source` object breaks the allowlist (empty = acceptable). Used by the package validator on a built package."""
    if not isinstance(source, Mapping):
        return ["source is not an object"]
    kind = source.get("kind")
    allowed = WORKER_SOURCE_KEYS.get(str(kind))
    if allowed is None:
        return [f"unknown source kind {kind!r}"]
    problems: list[str] = []
    if kind_expected is not None and kind != kind_expected:
        problems.append(f"source kind {kind!r} does not match the status (expected {kind_expected})")
    problems += [f"key '{key}' is not an allowed worker source field" for key in sorted(set(source) - allowed)]
    problems += [f"required worker source field '{key}' is missing" for key in sorted(WORKER_SOURCE_REQUIRED[str(kind)] - set(source))]
    problems += [f"{path}: prohibited key '{key}'" for path, key in find_prohibited(source, "source")]
    return problems


def statement_problems(statement: Mapping[str, Any]) -> list[str]:
    """Why a worker-facing statement object breaks the allowlist: unknown top-level keys, prohibited keys at any depth."""
    problems = [f"key '{key}' is not an allowed worker statement field" for key in sorted(set(statement) - WORKER_STATEMENT_KEYS)]
    problems += [f"{path}: prohibited key '{key}'" for path, key in find_prohibited(statement, "statement")]
    return problems
