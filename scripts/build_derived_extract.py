"""Write the derived main-label extract (physical pages 1-40) of the Paraquat composite PDF (N4).

  python scripts/build_derived_extract.py

Reads benchmark/g1/corpus/pdfs/087290-00035-20220824.pdf (read only; never rewritten). Writes
data/source-documents/087290-00035-20220824/087290-00035-20220824-main-p01-40.pdf and its metadata.json. If they already exist they
must be byte-identical to a fresh derivation; nothing is overwritten otherwise. The catalog builder only reads and re-verifies them.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from ev_pipeline.release.accepted_catalog import DERIVED_DIR, DERIVED_NAME, PARAQUAT_SHA, derived_metadata  # noqa: E402
from ev_pipeline.release.derived_extract import build_extract  # noqa: E402
from ev_pipeline.util import pretty_json  # noqa: E402


def main() -> int:
    parent = ROOT / "benchmark" / "g1" / "corpus" / "pdfs" / "087290-00035-20220824.pdf"
    data, record = build_extract(parent, PARAQUAT_SHA, 1, 40)
    meta = pretty_json(derived_metadata(record)).encode("utf-8")
    out = ROOT / DERIVED_DIR
    pdf_path, meta_path = out / DERIVED_NAME, out / "metadata.json"
    for path, content in ((pdf_path, data), (meta_path, meta)):
        if path.exists() and path.read_bytes() != content:
            sys.stderr.write(f"{path.relative_to(ROOT)} exists and differs from a fresh derivation; refusing to overwrite\n")
            return 1
    out.mkdir(parents=True, exist_ok=True)
    for path, content in ((pdf_path, data), (meta_path, meta)):
        if not path.exists():
            path.write_bytes(content)
        if path.read_bytes() != content:
            sys.stderr.write(f"{path.relative_to(ROOT)} did not verify after writing\n")
            return 1
    sys.stdout.write(json.dumps({"pdf": pdf_path.relative_to(ROOT).as_posix(), "sha256": record["sha256"], "bytes": record["bytes"],
                                 "pageCount": record["pageCount"], "parentPageRange": record["parentPageRange"],
                                 "excludedParentPages": record["excludedParentPages"]}, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
