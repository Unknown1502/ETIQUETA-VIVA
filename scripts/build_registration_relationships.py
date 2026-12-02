"""Derive typed registration relationships for the catalog products from their preserved PPLS records (N3).

  python scripts/build_registration_relationships.py

Writes data/registration-relationships/relationships.json. Reads the committed catalog and the preserved PPLS records only; the
catalog itself is not changed (integrating the relationships into the published catalog is N4).
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from ev_pipeline.ppls.relationships import catalog_audit, relationships_from_item  # noqa: E402
from ev_pipeline.util import portable_canonical, pretty_json, sha256_text  # noqa: E402

OUT = ROOT / "data" / "registration-relationships" / "relationships.json"
RECORDS = {  # catalog product -> preserved PPLS record (read only)
    "61842-55": "data/source-documents/061842-00055-20250729/ppls-352-384.json",
    "87290-35": "benchmark/g1/corpus/ppls/87290-35.json",
}


def derive(root: Path = ROOT) -> dict:
    catalog = json.loads((root / "app" / "public" / "data" / "index.json").read_text(encoding="utf-8"))
    products, relationships, records = [], {}, []
    for product in catalog["products"]:
        rel = RECORDS[product["productId"]]
        raw = (root / rel).read_bytes()
        items = [i for i in json.loads(raw)["items"] if i.get("eparegno") == product["productId"]]
        if len(items) != 1:
            raise SystemExit(f"{rel}: expected exactly one item for {product['productId']}, found {len(items)}")
        provenance = {"source": "EPA_PPLS", "recordPath": rel, "recordSha256": hashlib.sha256(raw).hexdigest()}
        relationships[product["productId"]] = relationships_from_item(items[0], provenance)
        products.append({"productId": product["productId"], "aliases": product.get("aliases", [])})
        records.append(provenance)
    body = {"schemaVersion": "1.0.0", "catalogIndexHash": catalog["indexHash"], "records": records, "relationships": relationships,
            "audit": catalog_audit(products, relationships),
            "note": "Typed relationships from explicit PPLS fields only. Integrated into the published catalog in N4."}
    body["integritySha256"] = sha256_text(portable_canonical(body))
    return body


def main() -> int:
    body = derive()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(pretty_json(body), encoding="utf-8", newline="\n")
    sys.stdout.write(json.dumps({"out": OUT.relative_to(ROOT).as_posix(), "integritySha256": body["integritySha256"], "audit": body["audit"],
                                 "counts": {k: len(v) for k, v in body["relationships"].items()}}, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
