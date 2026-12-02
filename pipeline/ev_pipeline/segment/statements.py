"""Statement segmentation (docs/09 §5-8, DATA-011). Pure over extracted lines; text is never silently dropped.

Lines that are dropped as page furniture (running headers/footers, "Page N") are listed in `Parsed.furniture`.
Every other line inside a section ends up in exactly one statement.

Behaviour is versioned (`SegmentRules`). `SEG_V1` is the default and reproduces the recorded G1 baseline byte for byte.
`SEG_V2` (G1-B) adds, each recorded in the statement's `ops` and `confidence`:
  - unreadable pages (no text layer, or mostly raw `(cid:N)` glyph ids) become one UNPARSED record per page instead of statements,
    and the section context is closed after them (their headers cannot be read);
  - page-number footers/headers in the page margin are page furniture, and give the printed page number;
  - a first-aid line "If swallowed: <instruction>" is split into the route header and the instruction (annotation protocol rows);
  - a sentence cut at a line/column/page boundary is rejoined when the next part has no marker of its own and starts lowercase;
  - statements that keep raw glyph ids are flagged LOW confidence (text unchanged).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field, replace
from typing import Any

from ev_pipeline.pdf.classify import classify_page
from ev_pipeline.pdf.extract import CID_RE, Line, PageData, Word
from ev_pipeline.pdf.textlayer import CID_TOKEN, cid_ratio
from ev_pipeline.pdf.textlayer import classify_page as classify_text_layer
from ev_pipeline.segment.sections import COVERED, OUT_OF_SCOPE, detect_header


@dataclass(frozen=True)
class SegmentRules:
    """Versioned segmentation behaviour. Add a new version for any change; never alter an existing one (G1 reproducibility)."""

    version: str = "seg-v1"
    unreadable_pages: bool = False
    page_number_margin: bool = False
    route_prefix_split: bool = False
    continuation_join: bool = False
    flag_glyph_ids: bool = False


SEG_V1 = SegmentRules()
SEG_V2 = SegmentRules("seg-v2", unreadable_pages=True, page_number_margin=True, route_prefix_split=True, continuation_join=True, flag_glyph_ids=True)
UNREADABLE_SECTION = "UNREADABLE"
MARGIN_SHARE = 0.06
PAGE_TAIL_RE = re.compile(r"(?:^|\s)page\s*(\d{1,3})\s*(?:of\s*\d{1,3})?\s*$", re.I)
ROUTE_PREFIX_RE = re.compile(r"^(?P<head>if\s+(?:swallowed|inhaled|in\s+eyes|on\s+skin(?:\s+or\s+clothing)?)\s*:)\s*(?P<rest>\S.*)$", re.I)
TERMINAL = (".", "!", "?", ":", ";")

BULLET_CHARS = ("\u2022", "\u25aa", "\u25e6", "\u2023", "\u00b7", "\u25cf", "*")
ROUTE_RE = re.compile(r"^(if\s+swallowed|if\s+on\s+skin|if\s+in\s+eyes|if\s+inhaled)", re.I)
ROUTE_KEY = {"swallowed": "SWALLOWED", "on": "SKIN", "in": "EYES", "inhaled": "INHALED"}
ABBREV = ("e.g.", "i.e.", "no.", "reg.", "approx.", "min.", "oz.", "u.s.", "etc.", "vs.", "inc.", "co.", "ltd.", "hrs.", "lb.", "lbs.", "fl.", "gal.", "max.", "dr.", "p.", "o.")
SENT_END = ".!?"
PAGE_NO_RE = re.compile(r"^page\s*\d+(\s*of\s*\d+)?$", re.I)
SINGLE_LINE = ("KOOROC", "SIGNAL")
RUP_MAX_LINES = 6


@dataclass
class Statement:
    statement_id: str
    label_file_id: str
    page: int
    bbox: tuple[float, float, float, float]
    section_id: str
    section_instance: int
    block_id: int
    role: str  # STATEMENT | HEADER | UNPARSED
    raw_text: str
    route: str | None = None
    list_header_id: str | None = None
    confidence: str = "HIGH"
    ops: list[str] = field(default_factory=list)
    # Provenance: one (page, column, bbox) per source line of the block this statement came from, in reading order.
    # A statement that is one sentence of a longer block carries the whole block's lines (sentence offsets are not tracked).
    lines: list[tuple[int, int, tuple[float, float, float, float]]] = field(default_factory=list)


@dataclass
class Parsed:
    label_file_id: str
    page_classes: dict[int, str]
    statements: list[Statement]
    section_instances: list[dict[str, Any]]
    signal_word: str | None
    n_pages: int
    furniture: list[dict[str, Any]] = field(default_factory=list)
    rules_version: str = "seg-v1"
    # SEG_V2 only: per page {kind, cidRatio, chars} (kind TEXT | NO_TEXT | GLYPH_IDS), and printed page numbers found in the margin.
    text_layer: dict[int, dict[str, Any]] = field(default_factory=dict)
    printed_pages: dict[int, int] = field(default_factory=dict)


def page_text_kind(page: PageData) -> tuple[str, float]:
    """Text-layer kind of one page from its extracted words (pdf.textlayer rules: NO_TEXT, GLYPH_IDS or TEXT)."""
    ratio = round(cid_ratio([w.text for ln in page.lines for w in ln.words]), 3)
    return classify_text_layer(page.n_chars, ratio), ratio


def _join_continuations(stmts: list[Statement]) -> list[Statement]:
    """SEG_V2: rejoin a sentence cut at a line, column or page boundary. The next part must be in the same section instance, start
    lowercase, carry no bullet marker of its own and follow a statement without terminal punctuation. Text is concatenated verbatim
    (a line-end hyphen is kept), every source line stays in `lines`, and the join is recorded; nothing is reworded."""
    out: list[Statement] = []
    remap: dict[str, str] = {}
    for s in stmts:
        if s.list_header_id in remap:
            s = replace(s, list_header_id=remap[s.list_header_id])
        prev = out[-1] if out else None
        if (prev is not None and prev.role == "STATEMENT" and s.role in ("STATEMENT", "HEADER")
                and prev.section_id == s.section_id and prev.section_instance == s.section_instance and prev.block_id != s.block_id
                and not prev.raw_text.rstrip().endswith(TERMINAL) and s.raw_text[:1].islower()
                and "bullet-stripped" not in s.ops and s.page in (prev.page, prev.page + 1)):
            text = prev.raw_text + s.raw_text if prev.raw_text.endswith("-") else prev.raw_text + " " + s.raw_text
            same_place = s.page == prev.page and bool(prev.lines) and bool(s.lines) and prev.lines[-1][1] == s.lines[0][1]
            bbox = (min(prev.bbox[0], s.bbox[0]), min(prev.bbox[1], s.bbox[1]), max(prev.bbox[2], s.bbox[2]), max(prev.bbox[3], s.bbox[3])) if s.page == prev.page else prev.bbox
            out[-1] = replace(prev, raw_text=text, role=s.role, bbox=bbox, lines=prev.lines + s.lines,
                              ops=prev.ops + s.ops + ["continuation-joined" if same_place else "continuation-joined-across-boundary"],
                              confidence="MEDIUM" if same_place and prev.confidence != "LOW" else "LOW")
            remap[s.statement_id] = prev.statement_id
            continue
        out.append(s)
    return out


def _is_marker(w: Word) -> bool:
    return w.is_bullet_glyph or bool(CID_RE.match(w.text)) or w.text in BULLET_CHARS


def route_of(left_text: str) -> str | None:
    m = ROUTE_RE.match(left_text.strip())
    if not m:
        return None
    return ROUTE_KEY.get(m.group(1).lower().split()[1])


def split_bullet(line: Line, route_cell_open: bool = False) -> tuple[str, str, bool, float]:
    """Return (left_cell_text, item_text, had_marker, item_x0). A marker counts only at line start, or right after a
    route/`:`-terminated left cell. A marker glyph elsewhere is ordinary text (e.g. '≥' rendered as (cid:116))."""
    words = line.words
    if not words:
        return "", "", False, 0.0
    if _is_marker(words[0]) and len(words) > 1:
        return "", " ".join(w.text for w in words[1:]), True, words[1].x0
    if words[0].text == "-" and len(words) > 1:
        return "", " ".join(w.text for w in words[1:]), True, words[1].x0
    if words[0].text == "." and len(words) > 1:
        return "", " ".join(w.text for w in words[1:]), True, words[1].x0
    for i in range(1, len(words) - 1):
        w = words[i]
        left = " ".join(x.text for x in words[:i])
        wrapped_cell = route_cell_open and i <= 3 and all(x.text.isalpha() and x.text.islower() for x in words[:i])
        is_left_cell = bool(ROUTE_RE.match(left)) or words[i - 1].text.endswith(":") or wrapped_cell
        if is_left_cell and (_is_marker(w) or w.text == "."):
            return left, " ".join(x.text for x in words[i + 1 :]), True, words[i + 1].x0
    return "", line.text, False, words[0].x0


def split_sentences(text: str) -> list[str]:
    """docs/09 §8: split at . ! ? followed by whitespace and an uppercase letter/bullet. Not inside parentheses, not after
    known abbreviations, not inside decimals."""
    out: list[str] = []
    depth, start, i, n = 0, 0, 0, len(text)
    while i < n:
        c = text[i]
        if c in "([":
            depth += 1
        elif c in ")]":
            depth = max(0, depth - 1)
        elif c in SENT_END and depth == 0:
            j = i + 1
            while j < n and text[j] in "\"'\u201d\u2019)":
                j += 1
            if j < n and text[j].isspace():
                k = j
                while k < n and text[k].isspace():
                    k += 1
                nxt = text[k] if k < n else ""
                head = text[start : i + 1].lower()
                last_tok = head.split()[-1] if head.split() else ""
                is_abbrev = any(last_tok == a or last_tok.endswith("." + a) or last_tok.endswith(a) and len(last_tok) <= len(a) + 1 for a in ABBREV)
                if (nxt.isupper() or nxt in "(\u201c\"[\u2022") and not is_abbrev:
                    out.append(text[start : j].strip())
                    start, i = k, k
                    continue
        i += 1
    tail = text[start:].strip()
    if tail:
        out.append(tail)
    return out


def _dehyphenate(parts: list[str], wordlist: set[str]) -> tuple[str, list[str]]:
    ops: list[str] = []
    out = ""
    for p in parts:
        if not out:
            out = p
            continue
        if out.endswith("-") and p[:1].islower():
            frag = re.search(r"([A-Za-z]+)-$", out)
            nxt = re.match(r"([A-Za-z]+)", p)
            joined = (frag.group(1) + nxt.group(1)).lower() if frag and nxt else ""
            if joined and joined in wordlist:
                out = out[:-1] + p
                ops.append(f"dehyphen:{joined}")
            else:
                out = out + p
                ops.append("hyphen-kept-join")
        else:
            out = out + " " + p
    return re.sub(r"[ \t]+", " ", out).strip(), ops


def _upper_ratio(t: str) -> float:
    letters = [c for c in t if c.isalpha()]
    return sum(c.isupper() for c in letters) / len(letters) if letters else 0.0


def is_caps_heading(t: str) -> bool:
    words = t.split()
    return 2 <= len(words) <= 8 and len(t) >= 8 and _upper_ratio(t) >= 0.9 and not t.rstrip().endswith((".", ",", ";"))


def find_furniture(pages: list[PageData], classes: dict[int, str]) -> set[str]:
    """Normalized line texts that repeat on many label pages (running headers/footers)."""
    label_pages = [p for p in pages if classes[p.page] not in ("LETTER", "NO_TEXT_LAYER")]
    if len(label_pages) < 4:
        return set()
    c: Counter[str] = Counter()
    for p in label_pages:
        seen = {re.sub(r"\d+", "#", l.text.strip().lower()) for l in p.lines if l.text.strip()}
        c.update(seen)
    return {t for t, n in c.items() if n >= max(4, int(0.4 * len(label_pages))) and len(t) > 3 and not t.startswith("#")}


def parse_label(label_file_id: str, pages: list[PageData], wordlist: set[str] | None = None, merge_lone_markers: bool = False,
                rules: SegmentRules = SEG_V1) -> Parsed:
    """`merge_lone_markers` (product path only; G1 keeps it off so its recorded numbers stay reproducible): a bullet glyph that sits
    alone on its own line marks the NEXT line as a bullet item instead of being glued into it as a stray glyph id.
    `rules` selects the versioned behaviour (module docstring); the default SEG_V1 is the recorded G1 baseline."""
    wordlist = wordlist or set()
    carry_marker = False
    classes = {p.page: classify_page(p) for p in pages}
    furniture_keys = find_furniture(pages, classes)
    text_layer: dict[int, dict[str, Any]] = {}
    printed: dict[int, set[int]] = {}
    if rules.unreadable_pages:
        for p in pages:
            kind, ratio = page_text_kind(p)
            text_layer[p.page] = {"kind": kind, "cidRatio": ratio, "chars": p.n_chars}
    stmts: list[Statement] = []
    instances: list[dict[str, Any]] = []
    furniture: list[dict[str, Any]] = []
    st = {"inst": 0, "block": 0, "seq": 0}

    cur_section: str | None = None
    cur_inst = 0
    rup_lines = 0
    route: str | None = None
    list_header: str | None = None
    buf: list[tuple[str, Line]] = []
    ops_buf: list[str] = []
    item_x0 = 0.0
    signal_lines: list[str] = []

    def emit(section: str, inst: int, role: str, rte: str | None, lh: str | None) -> None:
        nonlocal buf, ops_buf
        if not buf:
            ops_buf = []
            return
        text, ops = _dehyphenate([t for t, _ in buf], wordlist)
        lines = [l for _, l in buf]
        st["block"] += 1
        pages_in = {l.page for l in lines}
        conf = "HIGH" if not (ops or ops_buf) else "MEDIUM"
        if len(pages_in) > 1 or "heuristic-break" in ops_buf:
            conf = "LOW"
        sents = split_sentences(text) if role == "STATEMENT" else [text]
        for s in sents:
            st["seq"] += 1
            s_conf, s_ops = conf, ops + ops_buf
            if rules.flag_glyph_ids and CID_TOKEN.search(s):
                s_conf, s_ops = "LOW", [*s_ops, "glyph-ids-in-text"]  # text kept verbatim; the glyph ids are not guessed
            stmts.append(
                Statement(
                    f"{label_file_id}:p{lines[0].page}:s{st['seq']}", label_file_id, lines[0].page,
                    (round(min(l.x0 for l in lines), 1), round(min(l.top for l in lines), 1),
                     round(max(l.x1 for l in lines), 1), round(max(l.bottom for l in lines), 1)),
                    section, inst, st["block"], role, s, rte, lh, s_conf, s_ops,
                    [(l.page, l.column, l.bbox) for l in lines],
                )
            )
        buf, ops_buf = [], []

    def flush(role: str = "STATEMENT") -> None:
        if cur_section is not None:
            emit(cur_section, cur_inst, role, route, list_header)
        else:
            nonlocal_clear()

    def nonlocal_clear() -> None:
        nonlocal buf, ops_buf
        buf, ops_buf = [], []

    def open_section(sid: str, page: int) -> None:
        nonlocal cur_section, cur_inst, route, list_header, rup_lines
        flush()
        st["inst"] += 1
        cur_inst = st["inst"]
        cur_section = sid if sid in COVERED + OUT_OF_SCOPE else None
        route, list_header, rup_lines = None, None, 0
        instances.append({"instance": cur_inst, "sectionId": sid, "page": page})

    for page in pages:
        if classes[page.page] in ("LETTER", "NO_TEXT_LAYER"):
            continue
        if rules.unreadable_pages and text_layer[page.page]["kind"] != "TEXT":
            # The page's text cannot be read, so neither can its headers: close the open section and record the page as one
            # UNPARSED record (raw text kept). Its statements are not "absent"; they are unreadable here.
            flush()
            cur_section, route, list_header = None, None, None
            st["inst"] += 1
            instances.append({"instance": st["inst"], "sectionId": UNREADABLE_SECTION, "page": page.page})
            kept = [l for l in page.lines if l.text.strip()]
            if kept:
                st["block"] += 1
                st["seq"] += 1
                stmts.append(Statement(
                    f"{label_file_id}:p{page.page}:s{st['seq']}", label_file_id, page.page,
                    (round(min(l.x0 for l in kept), 1), round(min(l.top for l in kept), 1), round(max(l.x1 for l in kept), 1), round(max(l.bottom for l in kept), 1)),
                    UNREADABLE_SECTION, st["inst"], st["block"], "UNPARSED", " ".join(l.text.strip() for l in kept), None, None, "LOW",
                    [f"unreadable-page:{text_layer[page.page]['kind']}"], [(l.page, l.column, l.bbox) for l in kept]))
            continue
        max_right = max((l.x1 for l in page.lines), default=0.0)
        for line in page.lines:
            text = line.text.strip()
            if not text:
                continue
            norm = re.sub(r"\d+", "#", text.lower())
            if PAGE_NO_RE.match(text) or norm in furniture_keys:
                furniture.append({"page": page.page, "text": text})
                if rules.page_number_margin and (m := PAGE_TAIL_RE.search(text)):
                    printed.setdefault(page.page, set()).add(int(m.group(1)))
                continue
            if rules.page_number_margin and (m := PAGE_TAIL_RE.search(text)) and (
                    line.bottom >= (1 - MARGIN_SHARE) * page.height or line.top <= MARGIN_SHARE * page.height):
                furniture.append({"page": page.page, "text": text, "rule": "margin-page-number"})
                printed.setdefault(page.page, set()).add(int(m.group(1)))
                continue
            marker_carried, carry_marker = carry_marker, False
            if merge_lone_markers and len(line.words) == 1 and _is_marker(line.words[0]) and cur_section is not None:
                carry_marker = True
                continue
            hdr = detect_header(text)

            if hdr == "SIGNAL":
                signal_lines.append(text)
                saved = (cur_section, cur_inst, route, list_header)
                flush()
                st["inst"] += 1
                instances.append({"instance": st["inst"], "sectionId": "SIGNAL", "page": page.page})
                buf.append((text, line))
                emit("SIGNAL", st["inst"], "STATEMENT", None, None)
                cur_section, cur_inst, route, list_header = saved
                continue
            if hdr == "KOOROC":
                open_section("KOOROC", page.page)
                buf.append((text, line))
                flush()
                cur_section = None
                continue
            if hdr:
                open_section(hdr, page.page)
                if cur_section is not None:
                    buf.append((text, line))
                    flush("HEADER")
                continue
            if cur_section is None:
                continue
            if cur_section == "RUP":
                rup_lines += 1
                if rup_lines > RUP_MAX_LINES or (_upper_ratio(text) < 0.6):
                    flush()
                    cur_section = None
                    continue

            left, item, had, ix0 = split_bullet(line, route_cell_open=(cur_section == "FIRST_AID" and route is not None))
            if marker_carried and not had:
                left, item, had, ix0 = "", text, True, line.words[0].x0
            if had:
                flush()
                r = route_of(left) if left else None
                if r:
                    route = r
                if item:
                    buf.append((item, line))
                    item_x0 = ix0
                    ops_buf.append("bullet-stripped")
                continue
            # not a bullet line
            if rules.route_prefix_split and cur_section == "FIRST_AID" and (rp := ROUTE_PREFIX_RE.match(text)):
                # "If swallowed: Call a poison control center ..." on one line: the route header and the instruction are separate
                # rows in the annotation protocol (and separate Guide entries). Both keep this line as their source location.
                flush()
                route = route_of(rp.group("head"))
                buf.append((rp.group("head"), line))
                ops_buf.append("route-prefix-split")
                flush("HEADER")
                list_header = stmts[-1].statement_id if stmts else None
                buf.append((rp.group("rest"), line))
                ops_buf.append("route-prefix-split")
                item_x0 = 0.0
                continue
            if text.endswith(":") and len(text.split()) <= 12:
                flush()
                if cur_section == "FIRST_AID":
                    route = route_of(text)  # "If swallowed:" sets the route; any other header clears it
                buf.append((text, line))
                flush("HEADER")
                list_header = stmts[-1].statement_id if stmts else None
                continue
            if is_caps_heading(text) and cur_section != "RUP":
                flush()
                if cur_section == "FIRST_AID":
                    route = route_of(text)
                buf.append((text, line))
                flush("HEADER")
                continue
            if buf:
                prev = buf[-1][1]
                if prev.column != line.column:
                    flush()
                elif line.x0 < item_x0 - 3 and item_x0 > 0 and line.page == prev.page:
                    flush()  # outdented: a new block after a bullet list. It does not belong to the preceding route.
                    item_x0 = 0.0
                    route = None
                elif (
                    line.page == prev.page
                    and abs(line.x0 - prev.x0) < 3
                    and not prev.text.rstrip().endswith((",", ";", ":", "-", "and", "or"))
                    and prev.text.rstrip()[-1:] not in ".!?"
                    and prev.x1 < 0.85 * max_right
                    and text[:1].isupper()
                    and prev.size == line.size
                ):
                    ops_buf.append("heuristic-break")
                    flush()
            buf.append((text, line))
    flush()
    if rules.continuation_join:
        stmts = _join_continuations(stmts)
    printed_pages = {p: next(iter(n)) for p, n in sorted(printed.items()) if len(n) == 1}  # two different numbers: not reliable
    return Parsed(label_file_id, classes, stmts, instances, _signal(signal_lines), len(pages), furniture,
                  rules.version, text_layer, printed_pages)


def _signal(lines: list[str]) -> str | None:
    for t in lines:
        m = re.match(r"^(DANGER|WARNING|CAUTION)", t, re.I)
        if m:
            return m.group(1).upper()
    return None
