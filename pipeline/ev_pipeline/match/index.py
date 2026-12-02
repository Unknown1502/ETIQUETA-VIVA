"""Guide index (docs/10 §4). Pure. Built only from VERIFIED entries unless `hypothetical=True`, which is for
diagnostics and never produces Spanish output downstream.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

from ev_pipeline.match.normalize import key


@dataclass(frozen=True)
class EntryRef:
    entry_id: str
    section: str
    page: int
    en: str
    es: str
    es_sha256: str
    verified: bool
    pairing_ok: bool


@dataclass
class GuideIndex:
    exact: dict[str, list[EntryRef]] = field(default_factory=dict)
    ambiguous_keys: set[str] = field(default_factory=set)
    n_spans: dict[int, dict[str, list[EntryRef]]] = field(default_factory=dict)  # sentence count -> key -> refs
    hypothetical: bool = False
    n_entries: int = 0

    def is_partial(self, k: str) -> EntryRef | None:
        for ek, refs in sorted(self.exact.items()):
            if len(ek) >= 25 and ek in k and ek != k:
                return refs[0]
        return None


def guide_key(en: str) -> str:
    """Key of a guide English phrase. Guide list items carry a leading '- ' marker that label statements lose when bullets are stripped."""
    e = en.strip()
    if e.startswith("- "):
        e = e[2:]
    return key(e)


def build_index(entries: list[dict[str, Any]], hypothetical: bool = False, sentence_split: Any = None) -> GuideIndex:
    idx = GuideIndex(hypothetical=hypothetical)
    by_key: dict[str, list[EntryRef]] = defaultdict(list)
    for e in sorted(entries, key=lambda e: e["entryId"]):
        verified = e.get("verification", {}).get("status") == "VERIFIED"
        pairing_ok = e.get("pairing") == "POSITIONAL_OK"
        if not hypothetical and not verified:
            continue
        if hypothetical and not pairing_ok:
            continue  # unpaired/misaligned entries are not even hypothetically usable
        if not e.get("en") or not e.get("es") or e.get("isTemplate"):
            continue
        ref = EntryRef(e["entryId"], e["section"], int(e["page"]), e["en"], e["es"], e["esSha256"], verified, pairing_ok)
        by_key[guide_key(e["en"])].append(ref)
        idx.n_entries += 1
    for k, refs in by_key.items():
        if len({r.es_sha256 for r in refs}) > 1:
            idx.ambiguous_keys.add(k)
        idx.exact[k] = refs
    if sentence_split is not None:
        for k, refs in idx.exact.items():
            n = len(sentence_split(refs[0].en.lstrip("- ")))
            if n >= 2:
                idx.n_spans.setdefault(n, {})[k] = refs
    return idx
