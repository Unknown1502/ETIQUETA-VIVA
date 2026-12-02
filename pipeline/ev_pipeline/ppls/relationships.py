"""Typed registration relationships from one PPLS product record (N3). Pure: no I/O, clock or network.

Only explicit PPLS fields create a relationship; nothing is inferred from similar product names or shared active ingredients:
- TRANSFER: `transfer_history[]` (previous_eparegno -> this registration). The date is kept only when PPLS gives a parseable one.
- OLD_REGISTRATION: a different registration number on this record's own label files (`pdffiles[].epa_reg_num`) that no transfer
  entry explains.
- ALTERNATE_BRAND: `altbrandnames[]` (ACTIVE) and `inactive_brand_names[]` (INACTIVE) of this same registration.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import datetime
from typing import Any

REG_NO = re.compile(r"^\d{1,6}-\d{1,5}(-\d{1,6})?$")
TYPES = ("TRANSFER", "OLD_REGISTRATION", "ALTERNATE_BRAND")


class RelationshipError(ValueError):
    pass


def _date(value: Any) -> tuple[str | None, str]:
    try:
        return datetime.strptime(str(value).strip(), "%B %d, %Y").date().isoformat(), "SOURCE_PROVIDED"
    except ValueError:
        return None, "UNAVAILABLE"


def relationships_from_item(item: dict[str, Any], provenance: dict[str, Any]) -> list[dict[str, Any]]:
    """Relationships of the registration in `item` (a validated PPLS `items[]` entry). `provenance` names the preserved record."""
    reg = str(item.get("eparegno", "")).strip()
    if not REG_NO.match(reg):
        raise RelationshipError(f"invalid eparegno {reg!r}")
    out: list[dict[str, Any]] = []
    files_by_reg: dict[str, list[str]] = {}
    for f in item.get("pdffiles") or []:
        files_by_reg.setdefault(str(f.get("epa_reg_num", "")).strip(), []).append(str(f.get("pdffile", "")))
    transferred: set[str] = set()
    for t in item.get("transfer_history") or []:
        prev = str(t.get("previous_eparegno") or "").strip()
        if not REG_NO.match(prev) or prev == reg:
            continue  # not a usable registration number: no relationship is created
        transferred.add(prev)
        date, status = _date(t.get("transferred_date"))
        out.append({"type": "TRANSFER", "fromRegNo": prev, "toRegNo": reg, "transferDate": date, "transferDateStatus": status,
                    "previousCompany": str(t.get("previous_company") or "").strip() or None,
                    "supportingLabelFiles": sorted(files_by_reg.get(prev, [])),
                    "provenance": {**provenance, "field": "transfer_history"}})
    for other in sorted(k for k in files_by_reg if k != reg and k not in transferred):
        if REG_NO.match(other):
            out.append({"type": "OLD_REGISTRATION", "regNo": other, "ofRegNo": reg, "labelFiles": sorted(files_by_reg[other]),
                        "provenance": {**provenance, "field": "pdffiles[].epa_reg_num"}})
    for field, key, status in (("altbrandnames", "altbrandname", "ACTIVE"), ("inactive_brand_names", "inactive_brand_name", "INACTIVE")):
        for b in item.get(field) or []:
            name = str(b.get(key) or "").strip()
            if name:
                out.append({"type": "ALTERNATE_BRAND", "name": name, "regNo": reg, "brandStatus": status, "provenance": {**provenance, "field": field}})
    return sorted(out, key=lambda r: (TYPES.index(r["type"]), r.get("fromRegNo") or r.get("regNo") or "", r.get("name") or ""))


def _keys(product_id: str, relationships: Iterable[dict[str, Any]]) -> set[str]:
    keys = {product_id}
    for r in relationships:
        if r["type"] == "TRANSFER":
            keys.add(r["fromRegNo"])
        elif r["type"] == "OLD_REGISTRATION":
            keys.add(r["regNo"])
    return keys


def catalog_audit(products: list[dict[str, Any]], relationships: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Aliases a catalog lists that no typed relationship explains, and registration numbers claimed by more than one product."""
    unexplained = {p["productId"]: sorted(set(p.get("aliases") or []) - _keys(p["productId"], relationships.get(p["productId"], [])))
                   for p in products}
    claims: dict[str, list[str]] = {}
    for p in products:
        for key in _keys(p["productId"], relationships.get(p["productId"], [])) | set(p.get("aliases") or []):
            claims.setdefault(key, []).append(p["productId"])
    return {"unexplainedAliases": {k: v for k, v in unexplained.items() if v},
            "collisions": {k: sorted(set(v)) for k, v in sorted(claims.items()) if len(set(v)) > 1}}
