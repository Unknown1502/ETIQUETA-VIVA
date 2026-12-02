"""G1 corpus selection (docs/16 §2, task 0.3). Reproducible: seed 20261126, source list = EPA RUP report (committed).

Procedure
1. Candidates = registration numbers in the RUP report, sorted by (company, product), shuffled with random.Random(20261126).
2. Forced includes (known-hard cases from docs/09 §12): 100-1295 and 89432-1, taken first.
3. Walk the shuffled list. For each candidate: PPLS fetch -> must be one Active product with a latest label PDF ->
   download -> must have a text layer -> must contain an AGRICULTURAL USE REQUIREMENTS header -> accept.
   Diversity cap (documented deviation from "first 20", needed to reach >= 8 registrants because Syngenta registers many
   RUPs): at most 3 labels per registrant. A candidate skipped for this reason is logged as such.
4. Stop at 20. Check constraints and report them honestly. Nothing here looks at matching results.

Outputs: benchmark/g1/corpus/{manifest.json, selection-log.md, pdfs/, ppls/}.
"""

from __future__ import annotations

import json
import random
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "pipeline"))
import pdfplumber  # noqa: E402

from ev_pipeline.labels.download import download_label  # noqa: E402
from ev_pipeline.pdf.extract import extract_pages  # noqa: E402
from ev_pipeline.ppls.client import EpaSession, FetchError  # noqa: E402
from ev_pipeline.ppls.schema import SchemaDriftError, validate_response  # noqa: E402
from ev_pipeline.segment.statements import parse_label  # noqa: E402
from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

CORPUS = Path(__file__).resolve().parent / "corpus"
RUP_PDF = CORPUS / "sources" / "rups-rpt-2025-03.pdf"
SEED = 20261126
TARGET = 20
FORCED = ["100-1295", "89432-1"]
MAX_PER_REGISTRANT = 3
MAX_CANDIDATES = 90
REG_RE = re.compile(r"^(\d{1,6}-\d{1,5})\s+\S")


def rup_candidates() -> list[str]:
    regs: set[str] = set()
    with pdfplumber.open(RUP_PDF) as pdf:
        for page in pdf.pages:
            for ln in (page.extract_text() or "").splitlines():
                m = REG_RE.match(ln.strip())
                if m:
                    regs.add(m.group(1))
    return sorted(regs, key=lambda r: tuple(int(x) for x in r.split("-")))


def main() -> int:
    for d in ("pdfs", "ppls"):
        (CORPUS / d).mkdir(parents=True, exist_ok=True)
    tmp = CORPUS / "_rejected_tmp"
    tmp.mkdir(exist_ok=True)
    all_regs = rup_candidates()
    order = list(all_regs)
    random.Random(SEED).shuffle(order)
    order = FORCED + [r for r in order if r not in FORCED]
    log: list[str] = []
    accepted: list[dict] = []
    per_registrant: dict[str, int] = {}
    t0 = time.time()
    with EpaSession() as s:
        for n, reg in enumerate(order[:MAX_CANDIDATES], 1):
            if len(accepted) >= TARGET:
                break
            def skip(reason: str) -> None:
                log.append(f"| {n} | {reg} | SKIP | {reason} |")
                sys.stdout.write(f"{n} {reg} SKIP {reason}\n")
                sys.stdout.flush()
            try:
                payload, raw = s.get_product_json(reg)
                products = validate_response(reg, payload)
            except (FetchError, SchemaDriftError, ValueError) as exc:
                skip(f"PPLS error: {exc}")
                continue
            if len(products) != 1:
                skip(f"PPLS returned {len(products)} items (ambiguous; not used)")
                continue
            p = products[0]
            if p.product_status != "Active":
                skip(f"status {p.product_status}")
                continue
            lf = p.latest_label()
            if lf is None:
                skip("no label PDF listed")
                continue
            reg_key = p.registrant or "?"
            if reg_key not in [a["registrant"] for a in accepted] and False:
                pass
            if reg not in FORCED and per_registrant.get(reg_key, 0) >= MAX_PER_REGISTRANT:
                skip(f"diversity cap: registrant {reg_key!r} already has {MAX_PER_REGISTRANT}")
                continue
            existing = CORPUS / "pdfs" / lf.pdffile
            if existing.exists():  # resumable: an earlier run already fetched this exact EPA file name
                data = existing.read_bytes()
                if not data.startswith(b"%PDF"):
                    skip("existing file is not a PDF")
                    continue
                d = type("D", (), {"data": data, "sha256": sha256_bytes(data), "bytes": len(data)})()
                pdf_path = existing
            else:
                try:
                    d = download_label(s, lf)
                except (FetchError, ValueError) as exc:
                    skip(f"download error: {exc}")
                    continue
                pdf_path = tmp / lf.pdffile
                pdf_path.write_bytes(d.data)
            try:
                pages = extract_pages(pdf_path)
                parsed = parse_label(lf.label_file_id, pages)
            except Exception as exc:  # noqa: BLE001 - logged, candidate skipped
                skip(f"extraction/segmentation failed: {exc!r}")
                pdf_path.unlink(missing_ok=True)
                continue
            if sum(pg.n_chars for pg in pages) == 0:
                skip("no text layer")
                pdf_path.unlink(missing_ok=True)
                continue
            if not any(i["sectionId"] == "AG_USE" for i in parsed.section_instances):
                skip("no AGRICULTURAL USE REQUIREMENTS header found")
                pdf_path.unlink(missing_ok=True)
                continue
            first_aid_routes = sum(1 for st in parsed.statements if st.section_id == "FIRST_AID" and st.route)
            final = CORPUS / "pdfs" / lf.pdffile
            if pdf_path != final:
                pdf_path.replace(final)
            (CORPUS / "ppls" / f"{reg}.json").write_bytes(raw)
            rec = {
                "queryRegNo": reg,
                "productId": p.product_id,
                "labelFileId": lf.label_file_id,
                "labelRegNo": lf.label_reg_no,
                "acceptedDate": lf.accepted_date,
                "sha256": d.sha256,
                "bytes": d.bytes,
                "pages": len(pages),
                "signalWordOnLabel": parsed.signal_word,
                "registrySignalWord": p.signal_word,
                "registrant": reg_key,
                "productName": p.product_name,
                "formulations": p.formulations,
                "bookletStyle": len(pages) >= 12,
                "firstAidTable": first_aid_routes >= 3,
                "pplsRawSha256": sha256_bytes(raw),
                "forced": reg in FORCED,
            }
            accepted.append(rec)
            per_registrant[reg_key] = per_registrant.get(reg_key, 0) + 1
            log.append(f"| {n} | {reg} | ACCEPT | {lf.label_file_id}; {reg_key}; label signal {parsed.signal_word}; {len(pages)} pages |")
            sys.stdout.write(f"{n} {reg} ACCEPT {lf.label_file_id} {reg_key} {parsed.signal_word}\n")
            sys.stdout.flush()

    dw = sum(1 for a in accepted if a["signalWordOnLabel"] in ("DANGER", "WARNING"))
    registrants = {a["registrant"] for a in accepted}
    forms = {f for a in accepted for f in a["formulations"]}
    constraints = {
        "count == 20": len(accepted) == TARGET,
        ">= 10 DANGER/WARNING on label": dw >= 10,
        ">= 8 registrants": len(registrants) >= 8,
        ">= 3 formulation types": len(forms) >= 3,
        ">= 2 booklet-style labels": sum(a["bookletStyle"] for a in accepted) >= 2,
        ">= 2 labels with first-aid tables": sum(a["firstAidTable"] for a in accepted) >= 2,
        "includes 000100-01295-20250703": any(a["labelFileId"] == "000100-01295-20250703" for a in accepted),
        "includes 089432-00001-20250821": any(a["labelFileId"] == "089432-00001-20250821" for a in accepted),
    }
    manifest = {
        "schemaVersion": "1.0.0",
        "createdAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": SEED,
        "sourceList": {"file": "sources/rups-rpt-2025-03.pdf", "sha256": sha256_bytes(RUP_PDF.read_bytes()),
                       "url": "https://www.epa.gov/system/files/documents/2025-03/rups-rpt.pdf", "candidates": len(all_regs)},
        "constraints": constraints,
        "labels": sorted(accepted, key=lambda a: a["labelFileId"]),
    }
    (CORPUS / "manifest.json").write_text(pretty_json(manifest), encoding="utf-8")
    md = [
        "# G1 corpus selection log", "",
        f"Seed {SEED}. Source: EPA RUP report (3/6/2025), {len(all_regs)} registration numbers, sorted by (company, product), shuffled with `random.Random({SEED})`.",
        f"Forced includes (docs/16 §2.3): {', '.join(FORCED)}. Diversity cap: at most {MAX_PER_REGISTRANT} labels per registrant (deviation from plain 'first 20', needed for the >= 8 registrants constraint).",
        f"Run took {time.time()-t0:.0f}s. Candidates examined: {len(log)}.", "",
        "## Constraint check", "", "| Constraint | Result |", "|---|---|",
        *[f"| {k} | {'PASS' if v else '**FAIL**'} |" for k, v in constraints.items()],
        "", f"DANGER/WARNING on label: {dw}. Registrants: {len(registrants)}. Formulation types: {sorted(forms)}.", "",
        "## Candidate log", "", "| # | Reg. No. | Result | Detail |", "|---|---|---|---|", *log, "",
        "Selection looked only at PPLS metadata and text structure. It did not look at matcher output.",
    ]
    (CORPUS / "selection-log.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    sys.stdout.write("CONSTRAINTS " + json.dumps(constraints) + "\nSELECTION_DONE\n")
    return 0 if all(constraints.values()) else 3


if __name__ == "__main__":
    raise SystemExit(main())
