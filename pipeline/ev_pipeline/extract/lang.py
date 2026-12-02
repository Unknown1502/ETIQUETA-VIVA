"""Language detection for label text (CHECK only; never produces text). English vs Spanish by function-word and accent evidence.

Used to keep Spanish that is PRINTED ON THE LABEL (an official bilingual label) out of the English source statements and to find
candidate English-Spanish pairs. Short or mixed text (a bilingual heading such as a signal word pair) is "unknown", not guessed.
"""

from __future__ import annotations

import re
from typing import Literal

Lang = Literal["en", "es", "unknown"]
# ev-allow-spanish: recognition lexicon for language detection, used to CHECK text, never to produce it
_ES = frozenset(
    # ev-allow-spanish: language-recognition lexicon; checks text and never produces safety content
    "el la los las del de que para por con una un se su sus al lo como más muy este esta estos estas sobre cuando debe deben entre sin hasta "
    # ev-allow-spanish: language-recognition lexicon; checks text and never produces safety content
    "es en y o si no ni use usar lave evite mantenga consulte siga producto agua piel ojos ropa también puede pueden según tiene tienen "
    # ev-allow-spanish: language-recognition lexicon; checks text and never produces safety content
    "personas otros otras cada todo toda donde porque durante después antes".split()
)
# ev-allow-spanish: letters and punctuation used only to recognize language
_ES_MARKS = re.compile(r"[áéíóúñü¿¡]")
_EN = frozenset(
    "the and of to in is for with not or be this that are from on by may do it as an at if when must can will all any other each use used "
    "before after during which should have has".split()
)
# ev-allow-spanish: character class used only to tokenize text for language recognition
_WORD = re.compile(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]+")
MIN_WORDS = 5
SHARED = frozenset({"no", "a", "o", "en", "use", "si", "es"})  # words that are valid in both languages are not evidence


def detect_language(text: str) -> Lang:
    words = [w.lower() for w in _WORD.findall(text)]
    if len(words) < MIN_WORDS:
        return "unknown"
    es = sum(1 for w in words if w in _ES and w not in SHARED)
    en = sum(1 for w in words if w in _EN and w not in SHARED)
    marks = len(_ES_MARKS.findall(text.lower()))
    es_score, en_score = es + min(marks, 4), en
    if es_score >= 3 and es_score >= 2 * max(en_score, 1):
        return "es"
    if en_score >= 2 and en_score >= 2 * max(es_score, 1):
        return "en"
    return "unknown"
