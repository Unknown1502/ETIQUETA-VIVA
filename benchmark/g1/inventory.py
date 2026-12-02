"""G1-A input inventory: raw SHA-256 and byte size of every frozen or human-owned G1 input, the manifest identities, and the
integrity checks. Read only; writes one JSON file into the output directory it is given.

  python benchmark/g1/inventory.py reports/g1/implementation/G1-A-inventory.json

No wall-clock value enters the file, so re-running it on unchanged inputs gives identical bytes.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(HERE))
import freeze as FZ  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

CORPUS = HERE / "corpus"
GUIDE = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
GROUPS = {
    "corpusPdfs": (CORPUS / "pdfs", "*.pdf"),
    "corpusManifests": (CORPUS, "*.*"),
    "corpusPplsRecords": (CORPUS / "ppls", "*.json"),
    "corpusSourceLists": (CORPUS / "sources", "*"),
    "guide": (GUIDE, "*.*"),
    "guideVerificationSheets": (GUIDE / "verification", "*"),
    "annotationPackages": (HERE / "annotation", "**/*"),
    "gold": (HERE / "gold", "*"),
    "audit": (HERE / "audit", "*"),
    "reviewerBSelection": (HERE / "review", "*"),
    "officialResults": (HERE / "results", "*"),
    "officialReports": (ROOT / "reports" / "g1", "*.*"),
}
# The 35 Paraquat bilingual-supplement candidate pairs (N2) are a separate evidence set: recorded here, never merged into G1.
SEPARATE_EVIDENCE = [ROOT / "data" / "review-candidates" / "087290-00035-20220824.json",
                     ROOT / "reports" / "release" / "source-candidates" / "087290-00035-20220824" / "row-candidates.csv"]
CODE = [(HERE, "*.py"), (ROOT / "pipeline" / "ev_pipeline", "**/*.py")]


def _file(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    return {"path": path.relative_to(ROOT).as_posix(), "bytes": len(raw), "sha256": sha256_bytes(raw)}


def _files(base: Path, pattern: str) -> list[Path]:
    if not base.exists():
        return []
    return sorted(p for p in base.glob(pattern) if p.is_file() and "__pycache__" not in p.parts)


def source_tree_identity() -> dict[str, Any]:
    """There is no Git repository, so the code revision is identified by a hash over (path, SHA-256) of every source file."""
    rows = [_file(p) for base, pat in CODE for p in _files(base, pat)]
    listing = "".join(f"{r['path']}\t{r['sha256']}\n" for r in rows)
    return {"method": "sha256 over sorted lines 'path<TAB>sha256' of benchmark/g1/*.py and pipeline/ev_pipeline/**/*.py",
            "files": len(rows), "sha256": sha256_bytes(listing.encode("utf-8"))}


def inventory() -> dict[str, Any]:
    groups = {name: [_file(p) for p in _files(base, pat)] for name, (base, pat) in GROUPS.items()}
    manifest = json.loads((CORPUS / "manifest.json").read_text(encoding="utf-8"))
    frozen = json.loads((CORPUS / "FROZEN.json").read_text(encoding="utf-8"))
    source = json.loads((GUIDE / "source.json").read_text(encoding="utf-8"))
    entries = json.loads((GUIDE / "entries.json").read_text(encoding="utf-8"))["entries"]
    verification = json.loads((GUIDE / "verification.json").read_text(encoding="utf-8"))
    pdf_by_name = {Path(f["path"]).stem: f for f in groups["corpusPdfs"]}
    label_checks = []
    for lab in manifest["labels"]:
        f = pdf_by_name.get(lab["labelFileId"])
        label_checks.append({"labelFileId": lab["labelFileId"], "productId": lab.get("productId"), "queryRegNo": lab.get("queryRegNo"),
                             "acceptedDate": lab.get("acceptedDate"), "manifestSha256": lab.get("sha256"), "manifestBytes": lab.get("bytes"),
                             "fileSha256": f["sha256"] if f else None, "fileBytes": f["bytes"] if f else None,
                             "match": bool(f) and f["sha256"] == lab.get("sha256") and f["bytes"] == lab.get("bytes")})
    statuses: dict[str, int] = {}
    for e in entries:
        s = e.get("verification", {}).get("status", "MISSING")
        statuses[s] = statuses.get(s, 0) + 1
    sheet_rows = {}
    for name in ("guide-verification-clean.csv", "guide-verification-flagged.csv"):
        with (GUIDE / "verification" / name).open(encoding="utf-8-sig", newline="") as h:
            rows = list(csv.DictReader(h))
        sheet_rows[name] = {"rows": len(rows), "rowsWithAnyReviewerField": sum(
            1 for r in rows if any((r.get(k) or "").strip() for k in ("reviewer_verdict", "reviewer_role", "reviewed_on", "pairing_override_confirmed")))}
    val = VD.validate(write=False)
    return {
        "schemaVersion": "1.0.0", "stage": "G1-A",
        "corpus": {"manifestSchemaVersion": manifest.get("schemaVersion"), "manifestCreatedAt": manifest.get("createdAt"),
                   "seed": manifest.get("seed"), "labels": len(manifest["labels"]), "frozenContentSha256": frozen.get("contentSha256"),
                   "frozenSha256File": (CORPUS / "FROZEN.sha256").read_text(encoding="utf-8").strip(),
                   "integrityProblems": FZ.check(CORPUS), "labelChecks": label_checks},
        "guide": {"edition": source.get("edition"), "corpusVersion": source.get("corpusVersion"), "pinnedPdfSha256": source.get("sha256"),
                  "pdfSha256": sha256_bytes((GUIDE / "stgpl-2e.pdf").read_bytes()), "entries": len(entries), "verificationStatuses": statuses,
                  "pairing": {p: sum(1 for e in entries if e.get("pairing") == p) for p in sorted({str(e.get("pairing")) for e in entries})},
                  "templates": sum(1 for e in entries if e.get("isTemplate")), "verificationDecisionsRecorded": len(verification["records"]),
                  "sheets": sheet_rows},
        "humanWork": {"complete": bool(val["complete"]), "checks": [{k: c[k] for k in ("id", "status", "detail")} for c in val["checks"]]},
        "separateEvidenceSetNotInG1": [_file(p) for p in SEPARATE_EVIDENCE],
        "sourceTree": source_tree_identity(),
        "files": groups,
    }


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        sys.stderr.write("usage: python benchmark/g1/inventory.py <output.json>\n")
        return 2
    out = Path(argv[0])
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = inventory()
    out.write_text(pretty_json(doc), encoding="utf-8", newline="\n")
    c = doc["corpus"]
    sys.stdout.write(json.dumps({"labels": c["labels"], "labelsMatchingManifest": sum(x["match"] for x in c["labelChecks"]),
                                 "integrityProblems": c["integrityProblems"], "guideEntries": doc["guide"]["entries"],
                                 "verificationStatuses": doc["guide"]["verificationStatuses"], "humanWorkComplete": doc["humanWork"]["complete"],
                                 "sourceTree": doc["sourceTree"]["sha256"][:16]}) + "\n")
    return 0 if not c["integrityProblems"] and all(x["match"] for x in c["labelChecks"]) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
