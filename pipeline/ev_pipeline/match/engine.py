"""Deterministic matcher (docs/10 §5). Pure: no I/O, clock, randomness or network. Fails closed.

Only the three MATCHED_* statuses may carry Spanish (`es_text`). In hypothetical mode the engine never fills
`es_text`; it reports HYPOTHETICAL_* statuses for ceiling analysis only.
Templates are disabled (no template is verified).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from ev_pipeline import ENGINE_NAME, ENGINE_VERSION
from ev_pipeline.match.index import EntryRef, GuideIndex, guide_key
from ev_pipeline.match.normalize import key, neg_count, numbers
from ev_pipeline.segment.sections import OUT_OF_SCOPE

MATCHED = ("MATCHED_EXACT", "MATCHED_EXACT_SPAN", "MATCHED_TEMPLATE")
UNIT_TOKENS = ("minutes", "minute", "hours", "hour", "days", "day", "ppm", "%", "percent", "oz", "gal", "lb", "ft", "in", "m", "seconds", "seconds", "feet", "inches")
ROUTE_PREFIX = {"if swallowed": "SWALLOWED", "if on skin": "SKIN", "if inhaled": "INHALED", "if in eyes": "EYES"}


@dataclass(frozen=True)
class Stmt:
    """Minimal statement view the matcher needs (decouples it from the segmenter)."""

    statement_id: str
    page: int
    bbox: tuple[float, float, float, float]
    section_id: str
    section_instance: int
    block_id: int
    role: str
    raw_text: str
    route: str | None = None
    list_header_id: str | None = None


@dataclass
class Result:
    statement_ids: tuple[str, ...]
    status: str
    es_text: str | None = None
    es_sha256: str | None = None
    entry_refs: tuple[str, ...] = ()
    guards: dict[str, str] = field(default_factory=dict)
    reason: str | None = None
    audit: dict[str, Any] | None = None


def _units(s: str) -> list[str]:
    toks = [t.strip(".,;:()") for t in key(s).replace("%", " % ").split()]
    return sorted(t for t in toks if t in UNIT_TOKENS)


def _route_prefix(entry_en: str) -> str | None:
    k = key(entry_en.lstrip("- "))
    for p, r in ROUTE_PREFIX.items():
        if k.startswith(p):
            return r
    return None


def run_guards(
    stmt_text: str, refs: Sequence[EntryRef], route: str | None, section: str, hypothetical: bool = False
) -> tuple[bool, dict[str, str]]:
    g: dict[str, str] = {}
    if section in OUT_OF_SCOPE:
        return False, {"G-SCOPE": "fail"}
    g["G-SCOPE"] = "pass"
    # Hypothetical mode (ceiling diagnostics) deliberately skips only G-VER; every other guard still applies.
    g["G-VER"] = "n/a (hypothetical)" if hypothetical else ("pass" if all(r.verified for r in refs) else "fail")
    g["G-AMB"] = "pass" if len({r.es_sha256 for r in refs}) == 1 else "fail"
    ref = refs[0]
    sk, ek = key(stmt_text), guide_key(ref.en)
    g["G-NEG"] = "pass" if neg_count(sk) == neg_count(ek) else "fail"
    nums_ok = numbers(sk) == numbers(ek) and all(n in ref.es for n in numbers(ref.en))
    g["G-NUM"] = "pass" if nums_ok else "fail"
    g["G-UNIT"] = "pass" if _units(sk) == _units(ek) else "fail"
    rp = _route_prefix(ref.en)
    g["G-ROUTE"] = "n/a" if (rp is None or route is None) else ("pass" if rp == route else "fail")
    g["G-PPE"] = "n/a"
    g["G-SLOT"] = "n/a"
    return all(v != "fail" for v in g.values()), g


def _audit(stmts: Sequence[Stmt], refs: Sequence[EntryRef], label_file_id: str, label_sha: str, corpus_version: str) -> dict[str, Any]:
    r = refs[0]
    xs0 = min(s.bbox[0] for s in stmts)
    return {
        "labelFileId": label_file_id,
        "labelSha256": label_sha,
        "page": stmts[0].page,
        "bbox": [xs0, min(s.bbox[1] for s in stmts), max(s.bbox[2] for s in stmts), max(s.bbox[3] for s in stmts)],
        "sourceText": " ".join(s.raw_text for s in stmts),
        "guide": {"edition": "STGPL-2e-2024-12", "section": r.section, "page": r.page, "entryId": r.entry_id},
        "engine": {"name": ENGINE_NAME, "version": ENGINE_VERSION, "corpusVersion": corpus_version},
    }


def match_all(
    stmts: Sequence[Stmt],
    idx: GuideIndex,
    label_file_id: str,
    label_sha256: str,
    corpus_version: str,
    sentence_split: Any,
) -> list[Result]:
    """Return one Result per input statement or span, in input order. Deterministic."""
    results: dict[int, Result] = {}
    covered: set[int] = set()
    exact_status = "HYPOTHETICAL_EXACT" if idx.hypothetical else "MATCHED_EXACT"
    span_status = "HYPOTHETICAL_EXACT_SPAN" if idx.hypothetical else "MATCHED_EXACT_SPAN"

    def accept(group: Sequence[Stmt], refs: Sequence[EntryRef], status: str) -> Result:
        ok, guards = run_guards(" ".join(s.raw_text for s in group), refs, group[0].route, group[0].section_id, idx.hypothetical)
        ids = tuple(s.statement_id for s in group)
        if not ok:
            return Result(ids, "UNMATCHED_GUARD_FAILED", None, None, (), guards, "guard failed: " + ",".join(k for k, v in guards.items() if v == "fail"))
        if idx.hypothetical:
            return Result(ids, status, None, None, tuple(r.entry_id for r in refs), guards, "hypothetical: entry not verified")
        r = refs[0]
        return Result(ids, status, r.es, r.es_sha256, tuple(x.entry_id for x in refs), guards, None,
                      _audit(group, refs, label_file_id, label_sha256, corpus_version))

    # 1. spans, longest first, same block only, non-overlapping; equal-length competing spans are rejected
    order = sorted(idx.n_spans, reverse=True)
    for n in order:
        table = idx.n_spans[n]
        hits: list[tuple[int, list[EntryRef]]] = []
        for i in range(0, len(stmts) - n + 1):
            grp = stmts[i : i + n]
            if len({(s.block_id, s.section_instance) for s in grp}) != 1 or any(j in covered for j in range(i, i + n)):
                continue
            k = key(" ".join(s.raw_text for s in grp))
            if k in table and k not in idx.ambiguous_keys:
                hits.append((i, table[k]))
        taken: set[int] = set()
        for i, refs in hits:
            span = set(range(i, i + n))
            if span & taken:
                for j in span:
                    results.setdefault(j, Result((stmts[j].statement_id,), "UNMATCHED_AMBIGUOUS", reason="overlapping equal-length spans"))
                continue
            taken |= span
            r = accept(stmts[i : i + n], refs, span_status)
            results[i] = r
            covered |= span

    # 2. singles
    for i, s in enumerate(stmts):
        if i in covered:
            continue
        sid = (s.statement_id,)
        if s.role == "UNPARSED":
            results[i] = Result(sid, "UNPARSED")
            continue
        if s.section_id in OUT_OF_SCOPE:
            results[i] = Result(sid, "OUT_OF_GUIDE_SCOPE")
            continue
        k = key(s.raw_text)
        if k in idx.ambiguous_keys:
            results[i] = Result(sid, "UNMATCHED_AMBIGUOUS", reason="same English key maps to different Spanish in the guide")
            continue
        found = idx.exact.get(k)
        if found:
            results[i] = accept([s], found, exact_status)
            continue
        part = idx.is_partial(k)
        results[i] = Result(sid, "UNMATCHED_PARTIAL" if part else "UNMATCHED_NO_ENTRY",
                            reason=f"contains {part.entry_id}" if part else None)

    out: list[Result] = []
    i = 0
    while i < len(stmts):
        cur = results.get(i)
        if cur is None:
            out.append(Result((stmts[i].statement_id,), "UNMATCHED_NO_ENTRY"))
            i += 1
            continue
        out.append(cur)
        i += len(cur.statement_ids)
    return out
