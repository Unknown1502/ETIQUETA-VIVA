"""English matching-key normalization (docs/10 §3). Pure: no I/O, no locale, no clock.

Display text is never passed through this module's output; it is used only for keys.
"""

from __future__ import annotations

import re
import unicodedata

_QUOTE_MAP = {
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"',
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u2032": "'",
    "\u2013": "-", "\u2014": "-", "\u2011": "-", "\u2212": "-",
    "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\u2007": " ",
}
_REMOVE = {"\u200b", "\u200c", "\u200d", "\ufeff", "\u00ae", "\u2122", "\u00a9"}
_TRANS = str.maketrans({**_QUOTE_MAP, **{c: None for c in _REMOVE}})
_WS = re.compile(r"\s+")
_SPACE_BEFORE = re.compile(r" ([,.;:)])")
_SPACE_AFTER = re.compile(r"\( ")

NEGATION_TOKENS = ("not", "no", "never", "none", "nor", "without", "unless", "cannot")
_NEG_WORD = re.compile(r"\b(" + "|".join(NEGATION_TOKENS) + r")\b")
_NEG_NT = re.compile(r"n't\b")
_DIGITS = re.compile(r"\d")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)*")

# Spanish negation markers (docs/10 §2.5). Used only for checks, never to produce text.
# ev-allow-spanish: negation-marker lexicon used for verification checks only, not safety text
ES_NEGATIONS = ("no", "nunca", "ni", "sin", "a menos que", "jamás", "nada", "ningún", "ninguna", "ninguno")
# ev-allow-spanish: regex character class of Spanish letters for word boundaries, not safety text
_ES_NEG = re.compile(r"(?<![\wáéíóúñü])(" + "|".join(re.escape(t) for t in ES_NEGATIONS) + r")(?![\wáéíóúñü])")


def key(s: str) -> str:
    """Matching key. Steps 1-7 of docs/10 §3, in order."""
    s = unicodedata.normalize("NFKC", s)
    s = s.translate(_TRANS)
    # NFKC may have produced characters covered by the map (e.g. from compatibility forms); map again.
    s = s.translate(_TRANS)
    s = s.casefold()
    s = _WS.sub(" ", s).strip()
    prev = None
    while prev != s:
        prev = s
        s = _SPACE_BEFORE.sub(r"\1", s)
        s = _SPACE_AFTER.sub("(", s)
    if s.endswith(".") and not s.endswith(".."):
        s = s[:-1].rstrip()
    return s


def neg_count(s: str) -> dict[str, int]:
    """Multiset of English negation tokens in a casefolded string (docs/10 N3)."""
    t = s.translate(_TRANS).casefold()
    counts: dict[str, int] = {}
    for m in _NEG_WORD.finditer(t):
        counts[m.group(1)] = counts.get(m.group(1), 0) + 1
    n = len(_NEG_NT.findall(t))
    if n:
        counts["n't"] = n
    return counts


def es_neg_count(s: str) -> int:
    return len(_ES_NEG.findall(s.casefold()))


def digits(s: str) -> str:
    return "".join(_DIGITS.findall(s))


def numbers(s: str) -> list[str]:
    return _NUMBER.findall(unicodedata.normalize("NFKC", s))
