"""Source merging (SAFE-001): decide, per English statement, what the product says when several sources speak.

Rules, in order:
  1. Two ELIGIBLE records that overlap are fine only if they agree: same Spanish, or the larger one's Spanish contains the smaller
     one's. Otherwise the sources DISAGREE, and the result is one AMBIGUOUS record with no Spanish (a person resolves it).
  2. An eligible record wins its statements over every non-eligible record.
  3. Remaining statements are claimed by non-eligible records in priority order (a reviewable candidate beats a bare "unavailable").
  4. A statement no record claimed still gets an UNAVAILABLE record. Nothing silently disappears.
Output follows label order. Pure; deterministic.
"""

from __future__ import annotations

from ev_pipeline.match.normalize import key
from ev_pipeline.translate.guide_exact import provenance_of
from ev_pipeline.translate.records import TranslationRecord
from ev_pipeline.translate.status import ELIGIBLE
from ev_pipeline.extract.label import ExtractedItem, LabelExtraction

ELIGIBLE_ORDER = ("VERIFIED_GUIDE_EXACT", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED", "VERIFIED_GUIDE_TEMPLATE")
# A conflict or a withdrawn approval must stay visible to reviewers, so they outrank a plain candidate.
OTHER_ORDER = ("AMBIGUOUS", "STALE_VERSION", "PENDING_REVIEW", "REJECTED", "UNAVAILABLE")


def _contains(big: TranslationRecord, small: TranslationRecord) -> bool:
    return bool(big.es_text and small.es_text and key(small.es_text) in key(big.es_text))


def _same_es(a: TranslationRecord, b: TranslationRecord) -> bool:
    return bool(a.es_text and b.es_text and key(a.es_text) == key(b.es_text))


def _ambiguous(ex: LabelExtraction, by_id: dict[str, ExtractedItem], recs: list[TranslationRecord], ids: list[str]) -> TranslationRecord:
    items = [by_id[i] for i in ids]
    return TranslationRecord(items[0].item_id, items[0].section_id or "", items[0].route, " ".join(i.text for i in items), "AMBIGUOUS",
                             provenance_of(ex, items), covers=list(ids),
                             reasons=["sources disagree: " + ", ".join(sorted({r.source.get("kind", r.status) for r in recs}))])


def merge_records(ex: LabelExtraction, groups: list[list[TranslationRecord]]) -> list[TranslationRecord]:
    items = [i for i in ex.items if i.kind == "STATEMENT" and i.lang != "es"]
    order = {i.item_id: n for n, i in enumerate(items)}
    by_id = {i.item_id: i for i in items}
    allr = [r for g in groups for r in g if all(i in order for i in r.ids)]  # a record about Spanish-on-label text is not an English statement
    elig = [r for r in allr if r.status in ELIGIBLE]
    other = [r for r in allr if r.status not in ELIGIBLE]

    final: list[TranslationRecord] = []
    claimed: set[str] = set()
    # 1. eligible records, merged by overlap component
    elig.sort(key=lambda r: (min(order[i] for i in r.ids), ELIGIBLE_ORDER.index(r.status)))
    comps: list[list[TranslationRecord]] = []
    for r in elig:
        hit = [c for c in comps if any(set(r.ids) & set(x.ids) for x in c)]
        merged = [r] + [x for c in hit for x in c]
        comps = [c for c in comps if c not in hit] + [merged]
    for c in comps:
        union = sorted({i for r in c for i in r.ids}, key=order.__getitem__)
        c.sort(key=lambda r: (-len(r.ids), ELIGIBLE_ORDER.index(r.status)))
        biggest = c[0]
        if all((set(r.ids) <= set(biggest.ids)) and (_same_es(biggest, r) or _contains(biggest, r)) for r in c[1:]):
            final.append(biggest)  # also the case for a component of one record
            claimed |= set(biggest.ids)
        else:
            final.append(_ambiguous(ex, by_id, c, union))
            claimed |= set(union)
    # 2-3. non-eligible records claim what is left, best first, never splitting a record
    other.sort(key=lambda r: (OTHER_ORDER.index(r.status), min(order[i] for i in r.ids)))
    for r in other:
        if claimed & set(r.ids):
            continue
        final.append(r)
        claimed |= set(r.ids)
    # 4. safety net
    for it in items:
        if it.item_id not in claimed and it.role in ("STATEMENT", "HEADER"):
            final.append(TranslationRecord(it.item_id, it.section_id or "", it.route, it.text, "UNAVAILABLE", provenance_of(ex, [it]),
                                           reasons=["no source produced a record for this statement"], covers=[it.item_id]))
    final.sort(key=lambda r: min(order[i] for i in r.ids))
    return final
