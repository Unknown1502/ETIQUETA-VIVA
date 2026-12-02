"""Documented, seeded, stratified selection of the labels reviewer B annotates independently (docs/16 §4).

Procedure (fully deterministic; seed 20261126; uses only frozen-manifest metadata, never parser statements or matcher results):
1. Each label gets attributes: signal:{DANGER|WARNING|CAUTION_OR_NONE}, size:{SHORT<=20 pages|MEDIUM 21-40|LONG>40}, firstaid_table:{yes|no},
   plus hard_case:yes for the two known-hard labels from docs/09 §12.
2. Greedy set cover over all attribute values present in the corpus. Each round picks the label that adds the most uncovered attribute
   values. Ties are broken by a fixed seeded shuffle of the labels. Stop when every value is covered and at least MIN_LABELS are chosen.
3. Remaining labels follow in the same seeded shuffle order as the EXTENSION order. If the double-annotated labels hold less than
   MIN_FRACTION of reviewer A's eligible statements once A has finished, B must add labels in extension order until they do.
Signal word and first-aid-table attributes are parser-derived (not yet human-confirmed); they are used only to spread the sample.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "pipeline"))
from ev_pipeline.util import pretty_json  # noqa: E402

SEED = 20261126
MIN_LABELS = 4
MIN_FRACTION = 0.20
HARD = {"000100-01295-20250703", "089432-00001-20250821"}
OUT = HERE / "review" / "reviewer-b-selection.json"


def attributes(label: dict[str, Any]) -> set[str]:
    sig = label["signalWordOnLabel"] if label["signalWordOnLabel"] in ("DANGER", "WARNING") else "CAUTION_OR_NONE"
    n = label["pages"]
    size = "SHORT" if n <= 20 else "MEDIUM" if n <= 40 else "LONG"
    a = {f"signal:{sig}", f"size:{size}", f"firstaid_table:{'yes' if label['firstAidTable'] else 'no'}"}
    if label["labelFileId"] in HARD:
        a.add("hard_case:yes")
    return a


def select(labels: list[dict[str, Any]], seed: int = SEED, min_labels: int = MIN_LABELS) -> dict[str, Any]:
    ids = sorted(l["labelFileId"] for l in labels)
    attrs = {l["labelFileId"]: attributes(l) for l in labels}
    universe = set().union(*attrs.values())
    order = list(ids)
    random.Random(seed).shuffle(order)
    rank = {lid: i for i, lid in enumerate(order)}
    covered: set[str] = set()
    chosen: list[str] = []
    rounds = []
    while True:
        remaining = [i for i in ids if i not in chosen]
        if not remaining:
            break
        best = max(remaining, key=lambda i: (len(attrs[i] - covered), -rank[i]))
        gain = attrs[best] - covered
        if covered >= universe and len(chosen) >= min_labels:
            break
        chosen.append(best)
        covered |= attrs[best]
        rounds.append({"pick": best, "newlyCovered": sorted(gain)})
    extension = [i for i in order if i not in chosen]
    return {
        "seed": seed, "minLabels": min_labels, "minFractionOfAStatements": MIN_FRACTION, "universe": sorted(universe),
        "selected": chosen, "rounds": rounds, "extensionOrder": extension,
        "attributes": {i: sorted(attrs[i]) for i in ids}, "pages": {l["labelFileId"]: l["pages"] for l in labels},
        "note": "Attributes signal and firstaid_table are parser-derived and unverified; used only to spread the sample.",
    }


def main() -> int:
    manifest = json.loads((HERE / "corpus" / "manifest.json").read_text(encoding="utf-8"))
    if OUT.exists():
        sys.stdout.write("selection already recorded; not overwriting\n")
        return 0
    sel = select(manifest["labels"])
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pretty_json(sel), encoding="utf-8")
    sys.stdout.write(json.dumps({"selected": sel["selected"], "pages": [sel["pages"][i] for i in sel["selected"]]}) + "\nSELECT_DONE\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
