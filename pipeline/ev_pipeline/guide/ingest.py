"""STGPL ingestion (docs/10 §2, task 0.4.1). Extracts English/Spanish quoted phrase pairs from guide section 6.

Output entries are ALL `NEEDS_MANUAL`. This module never sets VERIFIED; that is a human act (steering rule A).
Pairing rule: within one subsection, the k-th English quote pairs with the k-th Spanish quote. If the counts
differ, or the pair is vertically misaligned, the entries are flagged and stay out of any index.
"""

from __future__ import annotations

import logging
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pdfplumber

from ev_pipeline.match.normalize import digits, es_neg_count, neg_count
from ev_pipeline.util import sha256_bytes

log = logging.getLogger(__name__)

EDITION = "STGPL-2e-2024-12"
FIRST_PAGE, LAST_PAGE = 9, 45
HEADING_RE = re.compile(r"^6(?:\.\d+)+$")
OPEN_Q, CLOSE_Q = "\u201c", "\u201d"
MAX_PAIR_DY = 40.0  # points between EN and ES openers before a pair is flagged
LINE_TOL = 2.5
BLANK_RE = re.compile(r"_{3,}")


def hash_side(text: str) -> str:
    """docs/10 §2.3: quotes removed, whitespace collapsed. Matches scripts/kiro_checks.entry_side_sha."""
    t = text.replace(OPEN_Q, "").replace(CLOSE_Q, "").replace('"', "")
    return sha256_bytes(re.sub(r"\s+", " ", t).strip().encode("utf-8"))


@dataclass
class Phrase:
    page: int
    top: float
    section: str
    text: str
    flag: str | None = None


def _lines(words: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    out: list[list[dict[str, Any]]] = []
    for w in sorted(words, key=lambda w: (round(w["top"], 1), w["x0"])):
        if out and abs(out[-1][0]["top"] - w["top"]) <= LINE_TOL:
            out[-1].append(w)
        else:
            out.append([w])
    for ln in out:
        ln.sort(key=lambda w: w["x0"])
    return out


def _join_lines(lines: list[str]) -> str:
    """Join wrapped lines. A line ending in a hyphenated word fragment (e.g. 'N-metil-') joins with no space."""
    out = ""
    for ln in lines:
        if not out:
            out = ln
        elif re.search(r"\S-$", out) and not out.endswith(" -"):
            out += ln
        else:
            out += " " + ln
    return re.sub(r"\s+", " ", out).strip()


def _headers(words: list[dict[str, Any]]) -> list[tuple[float, float, float]]:
    """Table headers on a page: (top, englishX0, spanishX0), from bold 'English' and 'Spanish' on one line."""
    out: list[tuple[float, float, float]] = []
    for ln in _lines(words):
        en = [w for w in ln if w["text"] == "English"]
        es = [w for w in ln if w["text"] == "Spanish"]
        if en and es and es[0]["x0"] > en[0]["x0"]:
            out.append((ln[0]["top"], en[0]["x0"], es[0]["x0"]))
    return out


def _cols_for(top: float, hdrs: list[tuple[float, float, float]], carried: tuple[float, float] | None) -> tuple[float, float] | None:
    """(englishX0, spanishX0) for a word at `top`: the nearest header above it on this page, else the last header of an earlier page."""
    above = [h for h in hdrs if h[0] <= top + 1]
    if above:
        h = above[-1]
        return h[1], h[2]
    return carried


def _extract_phrases(pdf: "pdfplumber.pdf.PDF") -> tuple[list[Phrase], list[Phrase], list[str]]:
    en: list[Phrase] = []
    es: list[Phrase] = []
    notes: list[str] = []
    heading = "6"
    carried: tuple[float, float] | None = None  # (englishX0, spanishX0) of the last header seen on an earlier page
    open_quote: dict[str, tuple[list[str], float, str, int, str | None]] = {}
    for pno in range(FIRST_PAGE, min(LAST_PAGE, len(pdf.pages)) + 1):
        page = pdf.pages[pno - 1]
        words = [w for w in page.extract_words(extra_attrs=["size"]) if 60 < w["top"] < 735]
        headings = []
        for ln in _lines(words):
            first = ln[0]
            if first["x0"] < 80 and first["size"] >= 12 and HEADING_RE.match(first["text"]):
                headings.append((first["top"], first["text"]))
        hdrs = _headers(words)
        sides: dict[str, list[dict[str, Any]]] = {"en": [], "es": []}
        for w in words:
            c = _cols_for(w["top"], hdrs, carried)
            if c is None:
                continue
            en_x, es_x = c
            if en_x - 4 <= w["x0"] < es_x - 4:
                sides["en"].append(w)
            elif w["x0"] >= es_x - 4:
                sides["es"].append(w)
        if hdrs:
            carried = (hdrs[-1][1], hdrs[-1][2])
        if not hdrs and carried is None and any(OPEN_Q in w["text"] for w in words):
            notes.append(f"page {pno}: quotes present but no English/Spanish table header known; skipped")
        for side, sink in (("en", en), ("es", es)):
            sel = sides[side]
            current: list[str] = []
            cur_line_words: list[str] = []
            in_q = False
            start_top = 0.0
            start_sec = heading
            start_page = pno
            flag: str | None = None
            if side in open_quote:  # a quote left open on the previous page continues here
                current, start_top, start_sec, start_page, flag = open_quote.pop(side)
                in_q = True
                flag = flag or "SPANS_PAGES"
            for ln in _lines(sel):
                for w in ln:
                    t = w["text"]
                    if not in_q and t.startswith(OPEN_Q):
                        in_q = True
                        start_page = pno
                        start_top = w["top"]
                        start_sec = next((h for top, h in reversed(headings) if top <= w["top"] + 1), heading)
                        cur_line_words = []
                        current = []
                        flag = None
                    if in_q:
                        if OPEN_Q in t[1:]:
                            flag = "NESTED_QUOTE"
                        cur_line_words.append(t)
                        if t.endswith(CLOSE_Q):
                            current.append(" ".join(cur_line_words))
                            txt = _join_lines(current).strip()
                            txt = txt[1:] if txt.startswith(OPEN_Q) else txt
                            txt = txt[:-1] if txt.endswith(CLOSE_Q) else txt
                            sink.append(Phrase(start_page, start_top, start_sec, txt.strip(), flag))
                            in_q, current, cur_line_words = False, [], []
                if in_q:
                    current.append(" ".join(cur_line_words))
                    cur_line_words = []
            if in_q:  # carry the open quote to the next page; resolved there or flagged at the end of the document
                open_quote[side] = (current, start_top, start_sec, start_page, flag)
        if headings:
            heading = headings[-1][1]
    for side, (cur, top, sec, pg, _flag) in open_quote.items():
        (en if side == "en" else es).append(Phrase(pg, top, sec, _join_lines(cur), "UNCLOSED_QUOTE_AT_DOCUMENT_END"))
    return en, es, notes


def _auto_checks(en: str, es: str) -> dict[str, Any]:
    """DATA-006 pre-checks. They inform the human reviewer; they never change status."""
    en_digits = digits(en)
    return {
        "numeralsInEnglishAppearInSpanish": all(d in digits(es) for d in set(en_digits)) if en_digits else True,
        "englishNegationCount": sum(neg_count(en).values()),
        "spanishNegationCount": es_neg_count(es),
        "negationPresentOnBothSides": (sum(neg_count(en).values()) > 0) == (es_neg_count(es) > 0),
    }


def build_entries(pdf_path: Path) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    with pdfplumber.open(pdf_path) as pdf:
        en, es, notes = _extract_phrases(pdf)
    by_sec_en: dict[str, list[Phrase]] = defaultdict(list)
    by_sec_es: dict[str, list[Phrase]] = defaultdict(list)
    for p in en:
        by_sec_en[p.section].append(p)
    for p in es:
        by_sec_es[p.section].append(p)
    sections = sorted(set(by_sec_en) | set(by_sec_es), key=lambda s: [int(x) for x in s.split(".")])
    entries: list[dict[str, Any]] = []
    mismatched: dict[str, tuple[int, int]] = {}
    for sec in sections:
        e_list, s_list = by_sec_en.get(sec, []), by_sec_es.get(sec, [])
        count_ok = len(e_list) == len(s_list)
        if not count_ok:
            mismatched[sec] = (len(e_list), len(s_list))
        for i in range(max(len(e_list), len(s_list))):
            e = e_list[i] if i < len(e_list) else None
            s = s_list[i] if i < len(s_list) else None
            seq = i + 1
            flags: list[str] = []
            if not count_ok:
                flags.append("COUNT_MISMATCH_IN_SUBSECTION")
            if e is None or s is None:
                flags.append("UNPAIRED")
            else:
                if abs(e.top - s.top) > MAX_PAIR_DY or e.page != s.page:
                    flags.append("ALIGNMENT_SUSPECT")
                flags += [f for f in (e.flag, s.flag) if f]
            en_t = e.text if e else ""
            es_t = s.text if s else ""
            is_tpl = bool(BLANK_RE.search(en_t) or BLANK_RE.search(es_t) or re.search(r"\(either [^)]* or [^)]*\)", en_t))
            entries.append(
                {
                    "schemaVersion": "1.0.0",
                    "entryId": f"STGPL2-{sec}-{seq:03d}",
                    "edition": EDITION,
                    "section": sec,
                    "page": (e or s).page if (e or s) else None,  # type: ignore[union-attr]
                    "en": en_t,
                    "es": es_t,
                    "enSha256": hash_side(en_t),
                    "esSha256": hash_side(es_t),
                    "isTemplate": is_tpl,
                    "pairing": "POSITIONAL_OK" if not flags else "FLAGGED",
                    "pairingFlags": flags,
                    "autoChecks": _auto_checks(en_t, es_t),
                    "verification": {"status": "NEEDS_MANUAL", "verifiedBy": None, "verifiedAt": None},
                }
            )
    report = {
        "phrasesEnglish": len(en),
        "phrasesSpanish": len(es),
        "entries": len(entries),
        "entriesPairingOk": sum(1 for e in entries if e["pairing"] == "POSITIONAL_OK"),
        "entriesFlagged": sum(1 for e in entries if e["pairing"] == "FLAGGED"),
        "templateCandidates": sum(1 for e in entries if e["isTemplate"]),
        "mismatchedSubsections": {k: list(v) for k, v in sorted(mismatched.items())},
        "notes": notes,
    }
    return entries, report
