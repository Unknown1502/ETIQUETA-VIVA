"""Freeze and verify the G1 corpus (docs/16 §2.5, §8). Does not modify any existing corpus file.

`python benchmark/g1/freeze.py freeze`  writes corpus/FROZEN.json, corpus/skipped-candidates.json, corpus/FROZEN.sha256 (refuses if already frozen).
`python benchmark/g1/freeze.py check`   recomputes everything from the files on disk and reports every mismatch. Exit 0 only if clean.

Evidence, because the folder is not under git: per-file SHA-256, source URLs derived only from validated `pdffile` names, the full
list of skipped candidates with reasons, and a re-derivation of the seeded candidate order from the stored EPA RUP report.
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "pipeline"))
from ev_pipeline.ppls.client import LABEL_BASE, PPLS_BASE  # noqa: E402
from ev_pipeline.ppls.schema import PDFFILE_RE  # noqa: E402
from ev_pipeline.util import canonical_json, pretty_json, sha256_bytes, sha256_text  # noqa: E402

CORPUS = HERE / "corpus"
ROW_RE = re.compile(r"^\|\s*(\d+)\s*\|\s*([\d-]+)\s*\|\s*(ACCEPT|SKIP)\s*\|\s*(.*?)\s*\|\s*$")


def parse_selection_log(text: str) -> list[dict[str, Any]]:
    rows = []
    for line in text.splitlines():
        m = ROW_RE.match(line)
        if m:
            rows.append({"order": int(m.group(1)), "queryRegNo": m.group(2), "result": m.group(3), "detail": m.group(4)})
    return rows


def _sha(p: Path) -> str:
    return sha256_bytes(p.read_bytes())


def build(corpus: Path = CORPUS) -> dict[str, Any]:
    manifest_bytes = (corpus / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    log_text = (corpus / "selection-log.md").read_text(encoding="utf-8")
    rows = parse_selection_log(log_text)
    labels = []
    for l in manifest["labels"]:
        pdffile = f"{l['labelFileId']}.pdf"
        assert PDFFILE_RE.match(pdffile), pdffile
        labels.append(
            {
                "labelFileId": l["labelFileId"],
                "queryRegNo": l["queryRegNo"],
                "productId": l["productId"],
                "labelRegNo": l["labelRegNo"],
                "acceptedDate": l["acceptedDate"],
                "pdffile": pdffile,
                "sourceUrl": LABEL_BASE + pdffile,
                "pplsUrl": PPLS_BASE + l["queryRegNo"],
                "pdfSha256": _sha(corpus / "pdfs" / pdffile),
                "pdfBytes": (corpus / "pdfs" / pdffile).stat().st_size,
                "pages": l["pages"],
                "pplsFile": f"ppls/{l['queryRegNo']}.json",
                "pplsRawSha256": _sha(corpus / "ppls" / f"{l['queryRegNo']}.json"),
                "registrant": l["registrant"],
                "signalWordOnLabelParserDerived": l["signalWordOnLabel"],
                "signalWordHumanVerified": False,
            }
        )
    src = corpus / "sources" / "rups-rpt-2025-03.pdf"
    doc: dict[str, Any] = {
        "schemaVersion": "1.0.0",
        "kind": "g1-corpus-freeze",
        "frozenAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": manifest["seed"],
        "manifestSha256": sha256_bytes(manifest_bytes),
        "manifestCreatedAt": manifest["createdAt"],
        "selectionLogSha256": sha256_text(log_text),
        "sourceList": {**manifest["sourceList"], "fileSha256Recomputed": _sha(src)},
        "labels": sorted(labels, key=lambda x: x["labelFileId"]),
        "candidatesExamined": len(rows),
        "accepted": [r for r in rows if r["result"] == "ACCEPT"],
        "skipped": [r for r in rows if r["result"] == "SKIP"],
        "constraintsAtSelection": manifest["constraints"],
        "note": "Signal words are parser-derived until the human reviewer records them (label-review.csv). Do not change the corpus after first results.",
    }
    doc["contentSha256"] = content_hash(doc)
    return doc


def content_hash(doc: dict[str, Any]) -> str:
    d = {k: v for k, v in doc.items() if k not in ("frozenAt", "contentSha256")}
    return sha256_text(canonical_json(d))


def freeze(corpus: Path = CORPUS) -> Path:
    target = corpus / "FROZEN.json"
    if target.exists():
        raise SystemExit("corpus is already frozen; refusing to overwrite FROZEN.json")
    doc = build(corpus)
    target.write_text(pretty_json(doc), encoding="utf-8")
    (corpus / "skipped-candidates.json").write_text(pretty_json({"seed": doc["seed"], "skipped": doc["skipped"], "accepted": doc["accepted"]}), encoding="utf-8")
    (corpus / "FROZEN.sha256").write_text(_sha(target) + "  FROZEN.json\n", encoding="utf-8")
    return target


def check(corpus: Path = CORPUS, verify_seed: bool = False) -> list[str]:
    """Return a list of problems (empty = frozen corpus intact)."""
    p: list[str] = []
    fz = corpus / "FROZEN.json"
    if not fz.exists():
        return ["corpus has not been frozen (FROZEN.json missing)"]
    doc = json.loads(fz.read_text(encoding="utf-8"))
    side = corpus / "FROZEN.sha256"
    if not side.exists() or side.read_text(encoding="utf-8").split()[0] != _sha(fz):
        p.append("FROZEN.json does not match FROZEN.sha256 (the freeze record itself was edited)")
    if doc.get("contentSha256") != content_hash(doc):
        p.append("FROZEN.json contentSha256 does not match its content")
    if _sha(corpus / "manifest.json") != doc["manifestSha256"]:
        p.append("manifest.json changed since freeze")
    if sha256_text((corpus / "selection-log.md").read_text(encoding="utf-8")) != doc["selectionLogSha256"]:
        p.append("selection-log.md changed since freeze")
    src = corpus / "sources" / "rups-rpt-2025-03.pdf"
    if not src.exists() or _sha(src) != doc["sourceList"]["fileSha256Recomputed"] or doc["sourceList"]["fileSha256Recomputed"] != doc["sourceList"]["sha256"]:
        p.append("RUP source list file missing or changed")
    listed = set()
    for l in doc["labels"]:
        pdf = corpus / "pdfs" / l["pdffile"]
        listed.add(l["pdffile"])
        if not PDFFILE_RE.match(l["pdffile"]) or l["sourceUrl"] != LABEL_BASE + l["pdffile"]:
            p.append(f"{l['labelFileId']}: source URL is not derived from a valid pdffile name")
        if not pdf.exists():
            p.append(f"{l['labelFileId']}: PDF missing")
        else:
            data = pdf.read_bytes()
            if sha256_bytes(data) != l["pdfSha256"] or len(data) != l["pdfBytes"]:
                p.append(f"{l['labelFileId']}: PDF hash/size changed")
            if not data.startswith(b"%PDF"):
                p.append(f"{l['labelFileId']}: not a PDF")
        ppls = corpus / l["pplsFile"]
        if not ppls.exists() or _sha(ppls) != l["pplsRawSha256"]:
            p.append(f"{l['labelFileId']}: raw PPLS response missing or changed")
        else:
            items = json.loads(ppls.read_text(encoding="utf-8")).get("items", [])
            if len(items) != 1 or items[0].get("eparegno") != l["productId"]:
                p.append(f"{l['labelFileId']}: PPLS record no longer shows product {l['productId']}")
            elif l["pdffile"] not in {x["pdffile"] for x in items[0].get("pdffiles", [])}:
                p.append(f"{l['labelFileId']}: pdffile not listed in the stored PPLS response (URL not provable)")
    on_disk = {x.name for x in (corpus / "pdfs").glob("*") if x.is_file()}
    if on_disk - listed:
        p.append(f"unlisted files in pdfs/: {sorted(on_disk - listed)}")
    if len(doc["labels"]) != 20:
        p.append(f"expected 20 labels, found {len(doc['labels'])}")
    if len(doc["accepted"]) != len(doc["labels"]):
        p.append("accepted records in the selection log do not match the label count")
    if any(not s["detail"] for s in doc["skipped"]):
        p.append("a skipped candidate has no recorded reason")
    if verify_seed:
        p += _check_seed(doc, corpus)
    return p


def _check_seed(doc: dict[str, Any], corpus: Path) -> list[str]:
    """Re-derive the shuffled candidate order from the stored RUP PDF and compare it with the order recorded in the log."""
    sys.path.insert(0, str(HERE))
    import select_corpus as sc  # noqa: PLC0415

    sc.RUP_PDF = corpus / "sources" / "rups-rpt-2025-03.pdf"
    import random

    regs = sc.rup_candidates()
    order = list(regs)
    random.Random(doc["seed"]).shuffle(order)
    order = sc.FORCED + [r for r in order if r not in sc.FORCED]
    recorded = [r["queryRegNo"] for r in sorted(doc["accepted"] + doc["skipped"], key=lambda r: r["order"])]
    if order[: len(recorded)] != recorded:
        return ["seeded candidate order re-derived from the RUP report does NOT match the selection log"]
    if len(regs) != doc["sourceList"]["candidates"]:
        return [f"RUP candidate count changed: {len(regs)} vs recorded {doc['sourceList']['candidates']}"]
    return []


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "check"
    if cmd == "freeze":
        t = freeze()
        sys.stdout.write(f"frozen: {t}\n")
        return 0
    probs = check(verify_seed="--seed" in argv)
    for x in probs:
        sys.stdout.write(f"PROBLEM: {x}\n")
    sys.stdout.write("CORPUS INTACT\n" if not probs else f"{len(probs)} problem(s)\n")
    return 0 if not probs else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
