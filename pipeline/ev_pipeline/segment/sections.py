"""Section header detection (docs/09 §6, DATA-010). Patterns are anchored at line start and case-insensitive.

Extra stop headers end a guide-covered section so warranty/directions text is not swept into it. The table is
meant to grow during G1 annotation; every addition must be reviewed.
"""

from __future__ import annotations

import re

COVERED = ("SIGNAL", "KOOROC", "RUP", "MISUSE", "FIRST_AID", "PRECAUTIONARY", "PPE", "ENV", "PHYSCHEM", "STORAGE")
OUT_OF_SCOPE = ("AG_USE", "DIRECTIONS")

def _loose(phrase: str) -> str:
    """Regex for a phrase that tolerates stray spaces between any two letters (small-caps text extracts as 'A GRICULTURAL U SE')."""
    return r"\s*".join(re.escape(c) for c in phrase.replace(" ", ""))


_HEADERS: list[tuple[str, re.Pattern[str]]] = [
    ("KOOROC", re.compile(r"^" + _loose("KEEP OUT OF REACH OF CHILDREN"), re.I)),
    ("RUP", re.compile(r"^" + _loose("RESTRICTED USE PESTICIDE") + r"(?![A-Za-z])", re.I)),
    ("FIRST_AID", re.compile(r"^" + _loose("FIRST AID") + r"(?![A-Za-z])", re.I)),
    ("PRECAUTIONARY", re.compile(r"^(" + _loose("PRECAUTIONARY STATEMENT") + r"S?(?![A-Za-z])|" + _loose("HAZARDS TO HUMANS") + ")", re.I)),
    ("PPE", re.compile(r"^(" + _loose("PERSONAL PROTECTIVE EQUIPMENT") + r"|\(?PPE\)?\s*$|" + _loose("ENGINEERING CONTROLS") + r"|" + _loose("USER SAFETY RECOMMENDATIONS") + ")", re.I)),
    ("ENV", re.compile(r"^" + _loose("ENVIRONMENTAL HAZARD") + r"S?(?![A-Za-z])", re.I)),
    ("PHYSCHEM", re.compile(r"^" + _loose("PHYSICAL") + r"\s*(OR|AND|/)\s*" + _loose("CHEMICAL HAZARD") + r"S?(?![A-Za-z])", re.I)),
    ("STORAGE", re.compile(r"^(" + _loose("STORAGE AND DISPOSAL") + "|" + _loose("PESTICIDE STORAGE") + "|" + _loose("PESTICIDE DISPOSAL") + "|" + _loose("CONTAINER HANDLING") + "|" + _loose("CONTAINER DISPOSAL") + r"|STORAGE(?![A-Za-z]))", re.I)),
    ("AG_USE", re.compile(r"^" + _loose("AGRICULTURAL USE REQUIREMENTS"), re.I)),
    ("DIRECTIONS", re.compile(r"^(" + _loose("GENERAL") + r"\s*)?" + _loose("DIRECTIONS FOR USE") + r"(?![A-Za-z])", re.I)),
    (
        "STOP",
        re.compile(
            r"^(CONDITIONS\s*OF\s*SALE|WARRANTY|LIMITATION\s*OF|NOTICE\s*:|NON-?TARGET\s*ORGANISM|RESISTANCE\s*MANAGEMENT|"
            r"PRODUCT\s*INFORMATION|USE\s*RESTRICTIONS|MIXING\b|APPLICATION\s*(INSTRUCTIONS|DIRECTIONS|METHODS)|SPRAY\s*DRIFT|"
            r"ENDANGERED\s*SPECIES|GENERAL\s*INFORMATION|ADJUVANTS?\b|CROP\s*(TABLE|USE)|TANK\s*MIX)",
            re.I,
        ),
    ),
]
_SIGNAL = re.compile(
    # ev-allow-spanish: bilingual signal-word tokens printed on labels, used only to DETECT a signal-word line, never output
    r"^(DANGER|WARNING|CAUTION)(\s*[/\-\u2013\u2014\u2022\u00b7|]*\s*(POISON|AVISO|PELIGRO|PRECAUCI[OÓ]N|VENENO|CUIDADO))*\s*[.:]?\s*$",
    re.I,
)
_SIGNAL_LABEL_STMT = re.compile(r"^(DANGER|WARNING|CAUTION)\b", re.I)


def _is_header_shaped(t: str, sid: str) -> bool:
    """A header line is short and is not a sentence. This rejects prose that merely starts with header words
    (e.g. 'First aid kits are available from the dealer.')."""
    if sid in ("KOOROC", "RUP"):
        return True  # these are themselves full statements; length is checked by the segmenter
    words = t.split()
    if len(words) > 12:
        return False
    return not t.rstrip().endswith((".", "!", "?")) or len(words) <= 3


def detect_header(line_text: str) -> str | None:
    """Return the section id this line opens, or None. Signal words only open SIGNAL when the line is just the word."""
    t = line_text.strip()
    if not t:
        return None
    for sid, rx in _HEADERS:
        if rx.match(t):
            if sid == "STOP" or _is_header_shaped(t, sid):
                return sid
            return None
    if _SIGNAL.match(t):
        return "SIGNAL"
    return None


def signal_word_on_label(lines: list[str]) -> str | None:
    """The label's own signal word: first line that is exactly a signal word (optionally bilingual/poison)."""
    for t in lines:
        m = _SIGNAL.match(t.strip())
        if m:
            return m.group(1).upper()
    return None
