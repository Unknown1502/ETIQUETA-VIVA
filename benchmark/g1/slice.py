"""Vertical slice (not the G1 benchmark): PPLS -> metadata -> label PDF -> extraction -> segmentation -> matching -> audit.

Usage: python benchmark/g1/slice.py 100-1295 [89432-1 ...]
Network is used only when the PDF is not already in benchmark/g1/slice/pdfs/. Output: benchmark/g1/slice/{labelFileId}.json
This directory is NOT the frozen corpus (docs/16 §2). Its labels are for developing the pipeline only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
from ev_pipeline.labels.download import download_label  # noqa: E402
from ev_pipeline.ppls.client import EpaSession  # noqa: E402
from ev_pipeline.ppls.schema import validate_response  # noqa: E402
from ev_pipeline.run import load_entries, process_label  # noqa: E402
from ev_pipeline.util import pretty_json  # noqa: E402

SLICE = Path(__file__).resolve().parent / "slice"
GUIDE = ROOT / "data" / "guide" / "STGPL-2e-2024-12"


def main(regs: list[str]) -> int:
    (SLICE / "pdfs").mkdir(parents=True, exist_ok=True)
    entries, source = load_entries(GUIDE)
    with EpaSession() as s:
        for reg in regs:
            payload, raw = s.get_product_json(reg)
            for p in validate_response(reg, payload):
                lf = p.latest_label()
                if lf is None:
                    continue
                pdf = SLICE / "pdfs" / lf.pdffile
                if not pdf.exists():
                    d = download_label(s, lf)
                    pdf.write_bytes(d.data)
                res = process_label(pdf, lf.label_file_id, entries, source["corpusVersion"])
                res["product"] = {
                    "queryRegNo": reg, "productId": p.product_id, "productName": p.product_name, "status": p.product_status,
                    "registrySignalWord": p.signal_word, "registrant": p.registrant, "labelRegNo": lf.label_reg_no,
                    "acceptedDate": lf.accepted_date,
                }
                (SLICE / f"{lf.label_file_id}.json").write_text(pretty_json(res), encoding="utf-8")
                sys.stdout.write(json.dumps({lf.label_file_id: res["summary"]}) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
