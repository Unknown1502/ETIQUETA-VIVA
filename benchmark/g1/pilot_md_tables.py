"""Table helpers shared by the pilot report writers."""

from __future__ import annotations

from typing import Any

import pilot as P

CATS = P.CATEGORIES


def pct(x: float | None) -> str:
    return P.pct(x)


def cat_row(label: str, s: dict[str, Any]) -> str:
    b = s["byCategory"]
    return f"| {label} | {s['statements']} | " + " | ".join(str(b[c]) for c in CATS) + " |"


def cat_table(scopes: list[tuple[str, dict[str, Any]]]) -> list[str]:
    head = "| Scope | Statements | " + " | ".join(CATS) + " |"
    return [head, "|" + "---|" * (len(CATS) + 2), *[cat_row(n, s) for n, s in scopes]]


def ceiling_row(label: str, s: dict[str, Any]) -> str:
    c = s["ceilings"]
    return (f"| {label} | {pct(c['A_exactOnly'])} | {pct(c['B_plusSegmentationFixable'])} | {pct(c['B2_plusFlaggedPairsIfHumansResolveThem'])} | "
            f"{pct(c['C_plusNearVariants_NOT_ACHIEVABLE_WITHOUT_FUZZY'])} | {pct(s['engineWouldMatchIfVerified'])} |")


def ceiling_table(scopes: list[tuple[str, dict[str, Any]]]) -> list[str]:
    return ["| Scope | A: exact only | B: A + segmentation-fixable | B2: B + flagged pairs resolved | C: + near variants (fuzzy; NOT allowed) | Engine would match if verified |",
            "|---|---|---|---|---|---|", *[ceiling_row(n, s) for n, s in scopes]]


def scopes(cov: dict[str, Any], probes: dict[str, dict[str, Any]]) -> list[tuple[str, dict[str, Any]]]:
    mm = cov["machineMeasurements"]
    out = [("**All 3 labels, all covered sections**", mm["pooledAllCoveredSections"]), ("**All 3 labels, core sections**", mm["pooledCoreSections"])]
    out += [(f"`{lid}` all sections", p["overall"]) for lid, p in probes.items()]
    out += [(f"`{lid}` core sections", p["coreSections"]) for lid, p in probes.items()]
    return out
