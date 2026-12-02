"""Number, range, comparator and unit extraction and comparison (SAFE-006, docs/10 G-NUM/G-UNIT). Pure; fails closed.

`quantities(text, lang)` returns normalized quantity facts. `compare(en, es)` lists every way the Spanish text's quantities differ
from the English text's. Anything that cannot be read with certainty (the Spanish "1.000" is 1000 in Spanish but 1 in English) is
reported as AMBIGUOUS, which counts as a failure, so a person decides.

This module only CHECKS text. It never produces Spanish words; the unit and comparator tables are used only to recognise them.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal

Lang = Literal["en", "es"]

# canonical unit -> (English surface forms, Spanish surface forms), accent-stripped and lowercase.
# ev-allow-spanish: unit-name lexicon used to CHECK Spanish text, never to produce it
_UNITS: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "hour": (("hour", "hours", "hr", "hrs"), ("hora", "horas", "h")),
    "minute": (("minute", "minutes", "min", "mins"), ("minuto", "minutos", "min")),
    "second": (("second", "seconds", "sec"), ("segundo", "segundos", "seg")),
    "day": (("day", "days"), ("dia", "dias")),
    "week": (("week", "weeks"), ("semana", "semanas")),
    "year": (("year", "years"), ("ano", "anos")),
    "foot": (("foot", "feet", "ft"), ("pie", "pies")),
    "inch": (("inch", "inches", "in"), ("pulgada", "pulgadas", "pulg")),
    "yard": (("yard", "yards", "yd"), ("yarda", "yardas")),
    "mile": (("mile", "miles"), ("milla", "millas")),
    "mph": (("mph",), ("mph",)),
    "ppm": (("ppm",), ("ppm",)),
    "ppb": (("ppb",), ("ppb",)),
    "percent": (("%", "percent", "percentage"), ("%", "por ciento", "porciento")),
    "ounce": (("ounce", "ounces", "oz"), ("onza", "onzas", "oz")),
    "fluid_ounce": (("fl oz", "fluid ounce", "fluid ounces"), ("onza fluida", "onzas fluidas")),
    "pound": (("pound", "pounds", "lb", "lbs"), ("libra", "libras", "lb", "lbs")),
    "gallon": (("gallon", "gallons", "gal"), ("galon", "galones", "gal")),
    "quart": (("quart", "quarts", "qt"), ("cuarto", "cuartos")),
    "pint": (("pint", "pints", "pt"), ("pinta", "pintas")),
    "cup": (("cup", "cups"), ("taza", "tazas")),
    "acre": (("acre", "acres"), ("acre", "acres")),
    "degree_f": (("\u00b0f",), ("\u00b0f",)),
    "psi": (("psi",), ("psi",)),
    "gram": (("gram", "grams", "g"), ("gramo", "gramos", "g")),
    "kilogram": (("kilogram", "kilograms", "kg"), ("kilogramo", "kilogramos", "kg")),
    "liter": (("liter", "liters", "litre", "l"), ("litro", "litros", "l")),
    "milliliter": (("milliliter", "milliliters", "ml"), ("mililitro", "mililitros", "ml")),
}
_SURFACE: dict[str, dict[str, str]] = {"en": {}, "es": {}}
for _canon_unit, (_en_forms, _es_forms) in _UNITS.items():
    for _f in _en_forms:
        _SURFACE["en"][_f] = _canon_unit
    for _f in _es_forms:
        _SURFACE["es"][_f] = _canon_unit

# ev-allow-spanish: comparator phrases used to CHECK that a Spanish text keeps "at least / at most", never to produce text
_CMP_EN = {"at least": ">=", "no less than": ">=", "not less than": ">=", "at most": "<=", "no more than": "<=", "not more than": "<=",
           "more than": ">", "less than": "<", "greater than": ">", "up to": "<=", "minimum": ">=", "maximum": "<=", "over": ">", "under": "<"}
_CMP_ES = {"al menos": ">=", "como minimo": ">=", "no menos de": ">=", "minimo": ">=", "como maximo": "<=", "no mas de": "<=",
           "maximo": "<=", "hasta": "<=", "mas de": ">", "menos de": "<", "mayor que": ">", "menor que": "<"}
_SYMBOLS = {"\u2265": ">=", "\u2264": "<=", ">=": ">=", "<=": "<=", ">": ">", "<": "<"}
_CMP_BY_LANG: dict[str, dict[str, str]] = {"en": {**_CMP_EN, **_SYMBOLS}, "es": {**_CMP_ES, **_SYMBOLS}}


def _cmp_alt(words: dict[str, str]) -> str:
    # accent-tolerant alternation, longest phrase first
    return "|".join(sorted((re.escape(w) for w in words), key=len, reverse=True))


_ES_ACCENTED = {"como minimo": r"como m[i\u00ed]nimo", "minimo": r"m[i\u00ed]nimo", "como maximo": r"como m[a\u00e1]ximo", "maximo": r"m[a\u00e1]ximo",
                "no mas de": r"no m[a\u00e1]s de", "mas de": r"m[a\u00e1]s de"}
_ES_CMP_RX = "|".join(sorted((_ES_ACCENTED.get(w, re.escape(w)) for w in _CMP_ES), key=len, reverse=True))
_EN_CMP_RX = "|".join(sorted((re.escape(w) for w in _CMP_EN), key=len, reverse=True))
_SYM_RX = "|".join(sorted((re.escape(s) for s in _SYMBOLS), key=len, reverse=True))

_NUM = r"(?:\d+/\d+|\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?)"  # fraction first: "1/2" must not be read as "1"
_TOKEN = re.compile(
    rf"(?P<cmp>(?:{_EN_CMP_RX}|{_ES_CMP_RX}|{_SYM_RX})\s*)?"
    rf"(?P<a>{_NUM})(?:\s*(?:-|\u2013|\u2014|\bto\b|\ba\b|\bhasta\b)\s*(?P<b>{_NUM}))?"
    rf"\s*-?\s*(?P<unit>%|\u00b0\s?F|[A-Za-z\u00c0-\u00ff]+(?:\s+[A-Za-z\u00c0-\u00ff]+)?)?",  # "24-hour" carries its unit after a hyphen
    re.I,
)
_LITERAL_DECIMAL_COMMA = re.compile(r"\d+,\d{1,2}")  # "2,4" in "2,4-D": copied verbatim into both languages it cannot have changed
_PLAIN = re.compile(r"\d+(?:\.\d+)?")


@dataclass(frozen=True)
class Quantity:
    low: str  # canonical exact value ("1/2" for 0.5 and for 1/2), or "?" when the token is ambiguous in its language
    high: str | None
    unit: str | None  # canonical unit id; "" when a word follows that is not a known unit; None when nothing follows
    comparator: str | None  # ">=", "<=", ">", "<"
    num_raw: str  # the number text exactly as written, e.g. "12-24"
    raw: str

    @property
    def ambiguous(self) -> bool:
        return self.low == "?" or self.high == "?"


def _strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if unicodedata.category(c) != "Mn")


def _exact(s: str) -> str:
    return str(Fraction(s))


def parse_number(tok: str, lang: Lang) -> str:
    """Canonical exact value, or '?' when the token cannot be read with certainty in `lang`.

    English: ',' groups thousands, '.' is the decimal point. Spanish: '.' groups thousands and ',' is the decimal comma, but
    US-printed Spanish text often uses '.' as the decimal point, so `1.5` is a decimal and `1.000` (1 or 1000?) is ambiguous.
    """
    if "/" in tok:
        n, d = tok.split("/")
        return "?" if int(d) == 0 else _exact(f"{int(n)}/{int(d)}")
    groups_comma = re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", tok)
    groups_dot = re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", tok)
    if lang == "en":
        if groups_comma:
            return _exact(tok.replace(",", ""))
        return "?" if "," in tok else _exact(tok)
    if groups_comma:
        return "?" if "." not in tok else _exact(tok.replace(",", ""))  # "1,000" may be 1.000 or 1000; "1,000.5" is English-style
    if groups_dot:
        return _exact(tok.replace(".", "").replace(",", ".")) if "," in tok else "?"
    if re.fullmatch(r"\d+,\d+", tok):
        return _exact(tok.replace(",", "."))
    return _exact(tok) if _PLAIN.fullmatch(tok) else "?"


def quantities(text: str, lang: Lang) -> list[Quantity]:
    t = unicodedata.normalize("NFKC", text)
    out: list[Quantity] = []
    for m in _TOKEN.finditer(t):
        a, b = m.group("a"), m.group("b")
        unit_raw, cmp_raw = (m.group("unit") or "").strip(), (m.group("cmp") or "").strip()
        unit = _match_unit(unit_raw, lang) if unit_raw else None
        cmp_c = _CMP_BY_LANG[lang].get(_strip_accents(cmp_raw)) if cmp_raw else None
        out.append(Quantity(parse_number(a, lang), parse_number(b, lang) if b else None, unit, cmp_c,
                            a + (f"-{b}" if b else ""), m.group(0).strip()))
    return out


def _match_unit(raw: str, lang: Lang) -> str:
    words = _strip_accents(raw).replace("\u00b0 f", "\u00b0f").split()
    table = _SURFACE[lang]
    if len(words) >= 2 and " ".join(words[:2]) in table:
        return table[" ".join(words[:2])]
    return table.get(words[0], "") if words else ""


@dataclass(frozen=True)
class Difference:
    kind: Literal["COUNT", "VALUE", "UNIT", "COMPARATOR", "AMBIGUOUS"]
    detail: str


def compare(en: str, es: str) -> list[Difference]:
    """Differences between the quantities of an English text and its Spanish counterpart. Empty list = they agree."""
    qe, qs = quantities(en, "en"), quantities(es, "es")
    if len(qe) != len(qs):
        return [Difference("COUNT", f"English has {len(qe)} quantities, Spanish has {len(qs)}")]
    diffs: list[Difference] = []
    for i, (e, s) in enumerate(zip(qe, qs, strict=True), start=1):
        literal = e.num_raw == s.num_raw and bool(_LITERAL_DECIMAL_COMMA.fullmatch(e.num_raw))
        if (e.ambiguous or s.ambiguous) and not literal:
            diffs.append(Difference("AMBIGUOUS", f"#{i} '{e.num_raw}' vs '{s.num_raw}' cannot be read with certainty"))
        elif not literal and (e.low, e.high) != (s.low, s.high):
            diffs.append(Difference("VALUE", f"#{i} {e.num_raw} vs {s.num_raw}"))
        if (e.unit or None) != (s.unit or None):
            diffs.append(Difference("UNIT", f"#{i} unit {e.unit!r} vs {s.unit!r}"))
        if e.comparator != s.comparator:
            diffs.append(Difference("COMPARATOR", f"#{i} {e.comparator!r} vs {s.comparator!r}"))
    return diffs


def same_quantities(en: str, es: str) -> bool:
    return not compare(en, es)
