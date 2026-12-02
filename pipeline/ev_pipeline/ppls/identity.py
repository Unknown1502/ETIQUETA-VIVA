"""Product identity resolution (docs/08 §3, SAFE-004, FR-004). Pure: no network, no clock.

A user types or scans a registration number. That number may be the product's current registration, an OLD registration that was
transferred (query 352-384 -> product 61842-55), a registration printed on one specific label version, or ambiguous. Nothing here
picks a product silently: the result says exactly what kind of match it is and whether the human must confirm.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from ev_pipeline.ppls.schema import REGNO_RE, Product

MatchKind = Literal["CURRENT", "PREVIOUS_TRANSFER", "LABEL_REGNO", "AMBIGUOUS", "NOT_FOUND", "INVALID", "SLN_UNSUPPORTED"]
_SEP = re.compile(r"[\s\-\u2010-\u2015\u2212._/]+")  # ASCII hyphen, Unicode dashes/minus, dot, underscore, slash, whitespace
_SLN = re.compile(r"^[A-Z]{2}[-\s]?\d{4,}$", re.I)


@dataclass(frozen=True)
class NormalizedRegNo:
    value: str | None
    status: Literal["OK", "INVALID", "SLN_UNSUPPORTED"]
    note: str = ""


def normalize_regno(raw: str) -> NormalizedRegNo:
    """`" 352 – 384 "` -> `352-384`; `000352-00384` -> `352-384`. Never guesses a missing separator (`352384` is INVALID)."""
    s = raw.strip()
    if _SLN.match(s):
        return NormalizedRegNo(None, "SLN_UNSUPPORTED", "state Special Local Need numbers are not supported")
    parts = [p for p in _SEP.split(s.replace("\u00a0", " ")) if p]
    if len(parts) not in (2, 3) or not all(p.isascii() and p.isdigit() for p in parts):  # "²".isdigit() is True; int("²") raises
        return NormalizedRegNo(None, "INVALID", "expected company-product[-distributor]")
    norm = "-".join(str(int(p)) for p in parts)
    if not REGNO_RE.match(norm):
        return NormalizedRegNo(None, "INVALID", "number out of range")
    return NormalizedRegNo(norm, "OK")


@dataclass(frozen=True)
class Candidate:
    product_id: str
    product_name: str
    registrant: str
    status: str
    kind: MatchKind
    transfer: dict[str, str] | None = None


@dataclass
class Resolution:
    query: str
    kind: MatchKind
    candidates: list[Candidate] = field(default_factory=list)
    requires_confirmation: bool = True
    preselected: str | None = None  # always None when more than one candidate or any transfer (rule D)
    message: str = ""


def alias_map(products: list[Product]) -> dict[str, list[tuple[str, MatchKind, dict[str, str] | None]]]:
    """alias -> [(productId, kind, transfer)]. Aliases: current id, every previous registration, every per-file label registration."""
    out: dict[str, list[tuple[str, MatchKind, dict[str, str] | None]]] = {}
    for p in products:
        out.setdefault(p.product_id, []).append((p.product_id, "CURRENT", None))
        for prev in p.transfers:
            out.setdefault(prev["previous_eparegno"], []).append((p.product_id, "PREVIOUS_TRANSFER", prev))
        for lf in p.label_files:
            if lf.label_reg_no and lf.label_reg_no != p.product_id:
                out.setdefault(lf.label_reg_no, []).append((p.product_id, "LABEL_REGNO", None))
    return out


def resolve(raw: str, products: list[Product]) -> Resolution:
    n = normalize_regno(raw)
    if n.status != "OK" or n.value is None:
        return Resolution(raw, n.status, message=n.note)  # type: ignore[arg-type]
    hits = alias_map(products).get(n.value, [])
    seen: dict[str, Candidate] = {}
    by_id = {p.product_id: p for p in products}
    rank = {"CURRENT": 0, "PREVIOUS_TRANSFER": 1, "LABEL_REGNO": 2}
    for pid, kind, transfer in hits:
        if pid in seen and rank[seen[pid].kind] <= rank[kind]:
            continue  # the same product reached through several aliases keeps its most specific match
        p = by_id[pid]
        seen[pid] = Candidate(pid, p.product_name, p.registrant, p.product_status, kind, transfer)
    cands = sorted(seen.values(), key=lambda c: c.product_id)
    if not cands:
        return Resolution(n.value, "NOT_FOUND", message="no product in the catalog or EPA response matches this number")
    if len(cands) > 1:
        return Resolution(n.value, "AMBIGUOUS", cands, True, None, "several products share this number; the user must choose one")
    c = cands[0]
    exact_current = c.kind == "CURRENT" and c.status == "Active"
    msg = {"CURRENT": "", "PREVIOUS_TRANSFER": f"this number was transferred; the current registration is {c.product_id}",
           "LABEL_REGNO": f"this number is printed on a label version of product {c.product_id}"}[c.kind]
    if c.status != "Active":
        msg = (msg + "; " if msg else "") + f"product status is {c.status}"
    return Resolution(n.value, c.kind, cands, requires_confirmation=True, preselected=c.product_id if exact_current else None, message=msg)
