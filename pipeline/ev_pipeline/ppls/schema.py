"""PPLS response validation (docs/08 §2, DATA-001) and identifier derivation (docs/08 §3)."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

log = logging.getLogger(__name__)

REGNO_RE = re.compile(r"^\d{1,6}-\d{1,5}(-\d{1,6})?$")
PDFFILE_RE = re.compile(r"^\d{6}-\d{5}-\d{8}\.pdf$")
REQUIRED_ITEM_FIELDS = ("eparegno", "productname", "product_status", "signal_word", "pdffiles")
KNOWN_ITEM_FIELDS = frozenset(
    {
        "active_ingredients", "altbrandnames", "cancel_flag", "cancellationreason", "companyagentinfo",
        "companyinfo", "eparegno", "formulations", "inactive_brand_names", "pdffiles", "pests",
        "product_status", "product_status_date", "productname", "registereddate", "rup_yn",
        "signal_word", "sites", "transfer_flag", "transfer_history", "types",
    }
)


class SchemaDriftError(ValueError):
    """A required field is missing or malformed (SCHEMA_DRIFT_ERROR)."""


@dataclass(frozen=True)
class LabelFile:
    label_file_id: str  # pdffile without .pdf
    pdffile: str
    label_reg_no: str
    accepted_date: str  # ISO yyyy-mm-dd


@dataclass
class Product:
    query_reg_no: str
    product_id: str
    product_name: str
    product_status: str
    signal_word: str
    rup: bool
    registrant: str
    formulations: list[str]
    sites: list[str]
    label_files: list[LabelFile]
    drift_info: list[str] = field(default_factory=list)
    transfers: list[dict[str, str]] = field(default_factory=list)
    active_ingredients: list[dict[str, str]] = field(default_factory=list)
    product_status_date: str = ""

    def latest_label(self) -> LabelFile | None:
        if not self.label_files:
            return None
        return max(self.label_files, key=lambda lf: (lf.accepted_date, lf.label_file_id))


def parse_accepted_date(value: str) -> str:
    return datetime.strptime(value.strip(), "%B %d, %Y").date().isoformat()


def _names(values: Any, key: str) -> list[str]:
    out: list[str] = []
    for v in values or []:
        if isinstance(v, dict) and v.get(key):
            out.append(str(v[key]))
        elif isinstance(v, str):
            out.append(v)
    return sorted(set(out))


def validate_response(query_reg_no: str, payload: Any) -> list[Product]:
    """Validate a PPLS JSON payload. Raises SchemaDriftError on structural problems."""
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list):
        raise SchemaDriftError("payload.items is not an array")
    products: list[Product] = []
    for idx, item in enumerate(payload["items"]):
        if not isinstance(item, dict):
            raise SchemaDriftError(f"items[{idx}] is not an object")
        for f in REQUIRED_ITEM_FIELDS:
            if f not in item:
                raise SchemaDriftError(f"items[{idx}] missing required field {f}")
        regno = str(item["eparegno"] or "")
        if not REGNO_RE.match(regno):
            raise SchemaDriftError(f"items[{idx}].eparegno malformed: {regno!r}")
        files: list[LabelFile] = []
        for j, pf in enumerate(item["pdffiles"] or []):
            name = str(pf.get("pdffile") or "")
            if not PDFFILE_RE.match(name):
                raise SchemaDriftError(f"items[{idx}].pdffiles[{j}].pdffile malformed: {name!r}")
            try:
                accepted = parse_accepted_date(str(pf.get("pdffile_accepted_date") or ""))
            except ValueError as exc:
                raise SchemaDriftError(f"items[{idx}].pdffiles[{j}] bad accepted date") from exc
            files.append(
                LabelFile(
                    label_file_id=name[:-4],
                    pdffile=name,
                    label_reg_no=str(pf.get("epa_reg_num") or ""),
                    accepted_date=accepted,
                )
            )
        drift = sorted(set(item) - KNOWN_ITEM_FIELDS)
        if drift:
            log.info("SCHEMA_DRIFT_INFO %s unknown fields %s", query_reg_no, drift)
        companies = item.get("companyinfo") or []
        registrant = str(companies[0].get("name") or "") if companies else ""
        products.append(
            Product(
                query_reg_no=query_reg_no,
                product_id=regno,
                product_name=str(item.get("productname") or ""),
                product_status=str(item.get("product_status") or ""),
                signal_word=str(item.get("signal_word") or ""),
                rup=str(item.get("rup_yn") or "").lower() == "yes",
                registrant=registrant,
                formulations=_names(item.get("formulations"), "formulation"),
                sites=_names(item.get("sites"), "site"),
                label_files=files,
                drift_info=drift,
                transfers=[
                    {k: str(t.get(k) or "") for k in ("previous_eparegno", "previous_company", "transferred_date")}
                    for t in (item.get("transfer_history") or [])
                    if isinstance(t, dict) and t.get("previous_eparegno")
                ],
                active_ingredients=[
                    {"name": str(a.get("active_ing") or ""), "percent": str(a.get("active_ing_percent") or ""),
                     "pcCode": str(a.get("pc_code") or ""), "casNumber": str(a.get("cas_number") or "")}
                    for a in (item.get("active_ingredients") or []) if isinstance(a, dict) and a.get("active_ing")
                ],
                product_status_date=str(item.get("product_status_date") or ""),
            )
        )
    return products
