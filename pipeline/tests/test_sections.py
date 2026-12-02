"""Header detection tolerance and false-positive guards (task 0.7). Requirements: 5.3.

Small-caps text extracts with stray spaces ('A GRICULTURAL U SE R EQUIREMENTS'). Loose matching must not turn prose into headers.
"""

from __future__ import annotations

import pytest

from ev_pipeline.segment.sections import detect_header


@pytest.mark.parametrize(
    ("text", "section"),
    [
        ("AGRICULTURAL USE REQUIREMENTS", "AG_USE"),
        ("A GRICULTURAL U SE R EQUIREMENTS", "AG_USE"),
        ("F IRST A ID", "FIRST_AID"),
        ("FIRST AID", "FIRST_AID"),
        ("P RECAUTIONARY S TATEMENTS", "PRECAUTIONARY"),
        ("Hazards to Humans and Domestic Animals", "PRECAUTIONARY"),
        ("E NVIRONMENTAL H AZARDS", "ENV"),
        ("Environmental Hazards", "ENV"),
        ("K EEP O UT OF R EACH OF C HILDREN", "KOOROC"),
        ("R ESTRICTED U SE P ESTICIDE", "RUP"),
        ("S TORAGE AND D ISPOSAL", "STORAGE"),
        ("DIRECTIONS FOR USE", "DIRECTIONS"),
        ("WARNING / AVISO", "SIGNAL"),
        ("WARNING AVISO", "SIGNAL"),  # real label forms found in the G1 corpus
        ("DANGER PELIGRO", "SIGNAL"),
        ("DANGER \u2022 PELIGRO \u2022 POISON", "SIGNAL"),
        ("DANGER - POISON", "SIGNAL"),
        ("DANGER", "SIGNAL"),
    ],
)
def test_headers_detected(text: str, section: str) -> None:
    assert detect_header(text) == section


@pytest.mark.parametrize(
    "text",
    [
        "First aid kits are available from the dealer.",
        "Environmental hazardous waste may be generated.",
        "Storage of this product near food is prohibited.",  # sentence about storage, not the header
        "Restricted use pesticides may be purchased only by certified applicators.",
        "Warning: do not mix with other products.",
        "Danger signs must be posted.",
        "WARNING AVISO this product is toxic to bees",  # a signal word followed by prose is not a signal-word line
        "CAUTION when handling",
        "Agricultural use of this product requires a permit.",
        "Precautionary measures should be followed.",
    ],
)
def test_prose_is_not_a_header(text: str) -> None:
    assert detect_header(text) is None
