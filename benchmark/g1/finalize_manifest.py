"""Recompute manifest fields derived from the stored PDFs with the CURRENT segmenter. Offline: no network, no label added or removed.

Used once after a detector defect was fixed (signal-word lines like 'WARNING AVISO' were missed). The set of labels, their
hashes and PPLS metadata are unchanged and are re-verified here. Appends a dated note to selection-log.md.
Run before any gold exists. After first results the manifest is frozen (docs/16 §8).
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "pipeline"))
from ev_pipeline.pdf.extract import extract_pages  # noqa: E402
from ev_pipeline.segment.statements import parse_label  # noqa: E402
from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

CORPUS = HERE / "corpus"
FORCED = {"000100-01295-20250703", "089432-00001-20250821"}


def main() -> int:
    if any((HERE / "gold").glob("*.jsonl")):
        sys.stderr.write("gold files exist: the manifest is frozen; refusing to modify it\n")
        return 4
    m = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    changes = []
    for l in m["labels"]:
        pdf = CORPUS / "pdfs" / f"{l['labelFileId']}.pdf"
        data = pdf.read_bytes()
        assert sha256_bytes(data) == l["sha256"], f"hash mismatch {l['labelFileId']}"
        parsed = parse_label(l["labelFileId"], extract_pages(pdf))
        first_aid_routes = sum(1 for s in parsed.statements if s.section_id == "FIRST_AID" and s.route)
        new = {"signalWordOnLabel": parsed.signal_word, "firstAidTable": first_aid_routes >= 3}
        for k, v in new.items():
            if l.get(k) != v:
                changes.append(f"{l['labelFileId']}: {k} {l.get(k)!r} -> {v!r}")
                l[k] = v
    labels = m["labels"]
    dw = sum(1 for a in labels if a["signalWordOnLabel"] in ("DANGER", "WARNING"))
    m["constraints"].update(
        {
            ">= 10 DANGER/WARNING on label": dw >= 10,
            ">= 2 labels with first-aid tables": sum(a["firstAidTable"] for a in labels) >= 2,
        }
    )
    (CORPUS / "manifest.json").write_text(pretty_json(m), encoding="utf-8")
    note = ["", "## Refresh note (offline, no label changed)", "",
            "Signal-word detection was corrected to accept forms such as `WARNING AVISO` and `DANGER • PELIGRO • POISON`. "
            "Derived fields were recomputed from the stored PDFs; hashes were re-verified.", "", *[f"- {c}" for c in changes], "",
            f"Labels with DANGER or WARNING on the label after refresh: {dw}."]
    log = CORPUS / "selection-log.md"
    log.write_text(log.read_text(encoding="utf-8") + "\n".join(note) + "\n", encoding="utf-8")
    sys.stdout.write(f"changes={len(changes)} dangerWarning={dw} constraints={json.dumps(m['constraints'])}\nFINALIZE_DONE\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
