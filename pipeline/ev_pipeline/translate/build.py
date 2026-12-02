"""Build a validated worker package for one label (SAFE-001, SAFE-002, SAFE-007). Orchestrates the pathways; decides nothing itself.

Inputs are all explicit: the extraction, the guide entries (with their human verification), the human submissions loaded from the
review store, and official pairings a person has already confirmed. Output is a package that has passed `validate_package`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from ev_pipeline.extract.label import LabelExtraction
from ev_pipeline.translate.guide_exact import provenance_of, records_from_guide
from ev_pipeline.translate.internal_provenance import internal_provenance_problems
from ev_pipeline.translate.merge import merge_records
from ev_pipeline.translate.official_label import find_pairs, records_from_pairs
from ev_pipeline.translate.package import assert_valid, build_package
from ev_pipeline.translate.records import TranslationRecord
from ev_pipeline.translate.workflow import Submission, apply_to_record


def _base(ex: LabelExtraction, statement_id: str) -> TranslationRecord | None:
    it = next((i for i in ex.items if i.item_id == statement_id and i.kind == "STATEMENT"), None)
    if it is None or it.lang == "es":
        return None
    return TranslationRecord(it.item_id, it.section_id or "", it.route, it.text, "UNAVAILABLE", provenance_of(ex, [it]),
                             reasons=["base record for a reviewed translation"], covers=[it.item_id])


def human_records(ex: LabelExtraction, submissions: Iterable[Submission]) -> list[TranslationRecord]:
    """One record per submission whose statement still exists in this extraction. Stale or rejected ones become their own status."""
    out: list[TranslationRecord] = []
    for sub in submissions:
        base = _base(ex, sub.statement_id)
        if base is not None:
            out.append(apply_to_record(base, sub))
    return out


def confirmed_official_records(ex: LabelExtraction, confirmed: Iterable[TranslationRecord]) -> list[TranslationRecord]:
    """Re-check stored official confirmations against THIS extraction. A confirmation for another label file or other English text is STALE."""
    items = {i.item_id: i for i in ex.items if i.kind == "STATEMENT"}
    out: list[TranslationRecord] = []
    for rec in confirmed:
        ok = (rec.source.get("labelSha256") == ex.sha256 and rec.provenance.label_sha256 == ex.sha256 and all(i in items for i in rec.ids)
              and " ".join(items[i].text for i in rec.ids) == rec.en_text)
        if ok:
            out.append(rec)
        elif all(i in items for i in rec.ids):
            out.append(TranslationRecord(rec.statement_id, rec.section_id, rec.route, " ".join(items[i].text for i in rec.ids), "STALE_VERSION",
                                         provenance_of(ex, [items[i] for i in rec.ids]), covers=list(rec.ids),
                                         reasons=["an official pairing was confirmed for a different label file or different English text"]))
    return out


def build_records(ex: LabelExtraction, entries: list[dict[str, Any]], *, submissions: Iterable[Submission] = (),
                  confirmed_official: Iterable[TranslationRecord] = (), corpus_version: str = "product") -> list[TranslationRecord]:
    guide = records_from_guide(ex, entries, corpus_version)
    official = records_from_pairs(ex, find_pairs(ex))
    return merge_records(ex, [guide, official, confirmed_official_records(ex, confirmed_official), human_records(ex, submissions)])


def label_block(ex: LabelExtraction, *, url: str, accepted_date: str | None, versions: list[str], document_path: str,
                document_bytes: int) -> dict[str, Any]:
    return {"labelFileId": ex.label_file_id, "sha256": ex.sha256, "url": url, "acceptedDate": accepted_date, "pages": ex.n_pages,
            "complete": ex.complete, "unreadablePages": ex.unreadable_pages, "signalWord": ex.signal_word, "versions": versions,
            "documentPath": document_path, "documentSha256": ex.sha256, "documentBytes": document_bytes}


def build_label_package(ex: LabelExtraction, entries: list[dict[str, Any]], *, product: Mapping[str, Any], url: str, accepted_date: str | None,
                        versions: list[str], document_path: str, document_bytes: int, built_at: str, guide: Mapping[str, Any],
                        capability_gates: Mapping[str, Any],
                        submissions: Iterable[Submission] = (), confirmed_official: Iterable[TranslationRecord] = (),
                        synthetic: bool = False, current_g1_decision: str | None = None,
                        current_g1_sha256: str | None = None) -> dict[str, Any]:
    recs = build_records(ex, entries, submissions=submissions, confirmed_official=confirmed_official)
    # The approval evidence is proven on the INTERNAL records first (DEC-036); only then are they projected into a worker package.
    internal = [problem for rec in recs for problem in internal_provenance_problems(rec)]
    if internal:
        raise ValueError("internal provenance validation failed\n" + "\n".join(internal))
    pkg = build_package(product=dict(product), label=label_block(ex, url=url, accepted_date=accepted_date, versions=versions,
                                                                    document_path=document_path, document_bytes=document_bytes),
                        records=recs, built_at=built_at, guide=dict(guide), capability_gates=dict(capability_gates), synthetic=synthetic)
    assert_valid(pkg, entries, current_g1_decision=current_g1_decision, current_g1_sha256=current_g1_sha256)
    return pkg
