"""Pathway 2: Spanish printed on the SAME registered label file (SAFE-001, SAFE-004, DEC-019).

Some EPA-accepted labels print Spanish next to the English. That Spanish is an official source, but only if
  1. it comes from the same label file (same product, same version, same SHA-256) as the English it is paired with, and
  2. a person confirmed that this Spanish text is the counterpart of that English text.
`find_pairs` proposes pairs from reading order. It never decides: every pair is a PENDING_REVIEW candidate visible only to
reviewers. `confirm` turns a pair into VERIFIED_OFFICIAL_LABEL after the same hard checks the human workflow uses.
Spanish text is copied verbatim from the label; nothing is translated, corrected or normalised.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from ev_pipeline.extract.label import ExtractedItem, LabelExtraction
from ev_pipeline.translate.guide_exact import provenance_of
from ev_pipeline.translate.records import TranslationRecord, text_sha
from ev_pipeline.translate.workflow import Actor, Problem, WorkflowError, check_translation
from ev_pipeline.util import sha256_text

ALIGNER = "adjacent-run-v1"
Alignment = Literal["ADJACENT_BLOCK", "POSITIONAL", "UNALIGNED"]
ExtractionState = Literal["EXTRACTED", "PARTIAL_TEXT_LAYER", "OCR_REQUIRED", "HUMAN_TRANSCRIBED"]


@dataclass(frozen=True)
class OfficialDocument:
    product_id: str
    label_file_id: str
    version_date: str
    source_url: str
    sha256: str
    bytes: int
    extraction_state: ExtractionState
    extraction_method: str


@dataclass
class OfficialPair:
    pair_id: str
    label_file_id: str
    label_sha256: str
    en_ids: list[str]
    es_ids: list[str]
    en_text: str
    es_text: str
    alignment: Alignment
    es_page: int
    es_bbox: tuple[float, float, float, float]
    problems: list[Problem] = field(default_factory=list)

    @property
    def offerable(self) -> bool:
        """Only a pair whose alignment is not UNALIGNED is shown to a reviewer as a candidate."""
        return self.alignment != "UNALIGNED"


def _blocks(run: list[ExtractedItem]) -> list[list[ExtractedItem]]:
    out: list[list[ExtractedItem]] = []
    for it in run:
        if out and out[-1][0].block_id == it.block_id and out[-1][0].section_instance == it.section_instance:
            out[-1].append(it)
        else:
            out.append([it])
    return out


def _runs(items: list[ExtractedItem]) -> list[tuple[str, list[ExtractedItem]]]:
    runs: list[tuple[str, list[ExtractedItem]]] = []
    for it in items:
        if it.lang not in ("en", "es"):
            runs.append(("x", []))  # unknown or bilingual text breaks adjacency
            continue
        if runs and runs[-1][0] == it.lang:
            runs[-1][1].append(it)
        else:
            runs.append((it.lang, [it]))
    return runs


def _bbox(items: list[ExtractedItem]) -> tuple[float, float, float, float]:
    return provenance_of_items(items)


def provenance_of_items(items: list[ExtractedItem]) -> tuple[float, float, float, float]:
    boxes = [bb for it in items for _, _, bb in it.lines] or [(0.0, 0.0, 0.0, 0.0)]
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))


def _pair(ex: LabelExtraction, en: list[ExtractedItem], es: list[ExtractedItem], alignment: Alignment) -> OfficialPair:
    en_text, es_text = " ".join(i.text for i in en), " ".join(i.text for i in es)
    return OfficialPair(sha256_text(f"{ex.sha256}|{en[0].item_id}|{es[0].item_id}")[:16], ex.label_file_id, ex.sha256,
                        [i.item_id for i in en], [i.item_id for i in es], en_text, es_text, alignment, es[0].page, _bbox(es),
                        check_translation(en_text, es_text))


def find_pairs(ex: LabelExtraction) -> list[OfficialPair]:
    """Pairs from reading order: an English run immediately followed by a Spanish run, both from this one label file."""
    seq = [it for it in ex.items if it.kind == "STATEMENT" and it.role in ("STATEMENT", "HEADER")]
    runs = _runs(seq)
    pairs: list[OfficialPair] = []
    for (la, a), (lb, b) in zip(runs, runs[1:], strict=False):
        if la != "en" or lb != "es" or not a or not b:
            continue
        ea, eb = _blocks(a), _blocks(b)
        if len(ea) == 1 and len(eb) == 1:
            pairs.append(_pair(ex, ea[0], eb[0], "ADJACENT_BLOCK"))
        elif len(ea) == len(eb):
            pairs += [_pair(ex, x, y, "POSITIONAL") for x, y in zip(ea, eb, strict=True)]
        else:
            pairs.append(_pair(ex, a, b, "UNALIGNED"))
    return pairs


def records_from_pairs(ex: LabelExtraction, pairs: list[OfficialPair]) -> list[TranslationRecord]:
    """PENDING_REVIEW records for offerable pairs (reviewer-only candidate) and a note for pairs that could not be aligned."""
    by_id = {i.item_id: i for i in ex.items}
    out: list[TranslationRecord] = []
    for p in pairs:
        en = [by_id[i] for i in p.en_ids]
        base = dict(statement_id=en[0].item_id, section_id=en[0].section_id or "", route=en[0].route, en_text=p.en_text,
                    provenance=provenance_of(ex, en), covers=list(p.en_ids))
        if not p.offerable:
            out.append(TranslationRecord(**base, status="UNAVAILABLE",  # type: ignore[arg-type]
                                         reasons=[f"Spanish text is printed on page {p.es_page} but could not be aligned with the English; a person must pair it"]))
            continue
        cand = {"origin": "OFFICIAL_LABEL", "pairId": p.pair_id, "es_text": p.es_text, "esPage": p.es_page, "esBbox": list(p.es_bbox),
                "alignment": p.alignment, "problems": [x.code for x in p.problems], "enIds": p.en_ids, "esIds": p.es_ids}
        out.append(TranslationRecord(**base, status="PENDING_REVIEW", candidate=cand,  # type: ignore[arg-type]
                                     reasons=["Spanish printed on the same label; awaiting a person's confirmation of the pairing"]))
    return out


def confirm(rec: TranslationRecord, pair: OfficialPair, actor: Actor, now: str, *, document: OfficialDocument,
            current_label_sha256: str, ack_warnings: bool = False, note: str = "") -> TranslationRecord:
    """A person confirms that `pair.es_text` is the official counterpart of the English statement(s). Fail closed."""
    if "approver" not in actor.roles:
        raise WorkflowError("only an approver can confirm an official pairing")
    if not all((document.product_id, document.label_file_id, document.version_date, document.source_url, document.sha256,
                document.bytes > 0, document.extraction_method)):
        raise WorkflowError("official source provenance is incomplete")
    if document.label_file_id != pair.label_file_id or document.sha256 != pair.label_sha256:
        raise WorkflowError("the official source document does not match the proposed pair")
    if not pair.offerable:
        raise WorkflowError("an UNALIGNED pair cannot be confirmed; pair the text manually")
    if pair.label_sha256 != current_label_sha256 or rec.provenance.label_sha256 != current_label_sha256:
        raise WorkflowError("the pair was found in a different label file than the one being published (STALE_VERSION)")
    if pair.en_text != rec.en_text or pair.en_ids[0] != rec.statement_id:
        raise WorkflowError("the pair does not belong to this statement")
    hard = [p for p in check_translation(pair.en_text, pair.es_text) if p.severity == "HARD"]
    if hard:
        raise WorkflowError("hard check failed: " + "; ".join(f"{p.code}: {p.detail}" for p in hard))
    warns = [p for p in check_translation(pair.en_text, pair.es_text) if p.severity == "WARN"]
    if warns and not (ack_warnings and note.strip()):
        raise WorkflowError("warnings need an explicit acknowledgement with a written note: " + "; ".join(p.code for p in warns))
    src: dict[str, Any] = {
        "kind": "OFFICIAL_LABEL", "productId": document.product_id, "labelFileId": pair.label_file_id,
        "documentId": document.label_file_id, "documentVersionDate": document.version_date, "sourceUrl": document.source_url,
        "documentSha256": document.sha256, "documentBytes": document.bytes, "extractionState": document.extraction_state,
        "extractionMethod": document.extraction_method, "labelSha256": pair.label_sha256, "esPage": pair.es_page,
        "esBbox": list(pair.es_bbox), "esStatementIds": pair.es_ids, "esSha256": text_sha(pair.es_text),
        "enPage": rec.provenance.page, "enBbox": list(rec.provenance.bbox), "alignment": pair.alignment,
        "associatedBy": f"system:{ALIGNER}",
        "confirmedBy": actor.actor_id, "confirmedAt": now, "statementIds": pair.en_ids,
        "acknowledged": [p.code for p in warns] if warns else [], "note": note.strip(),
    }
    return TranslationRecord(rec.statement_id, rec.section_id, rec.route, rec.en_text, "VERIFIED_OFFICIAL_LABEL", rec.provenance,
                             es_text=pair.es_text, source=src, approvals=[{"actor": actor.actor_id, "at": now, "decision": "CONFIRM_PAIRING"}],
                             synthetic=rec.synthetic, covers=list(pair.en_ids))
