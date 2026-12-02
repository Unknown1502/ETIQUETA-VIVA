"""Record one live PPLS response as a test fixture (task 0.2). Network access: one request through EpaSession.

Usage: python scripts/record_ppls_fixture.py 352-384 pipeline/tests/fixtures
Writes the raw bytes unchanged plus a sidecar .meta.json with fetch date, URL and SHA-256.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
from ev_pipeline.ppls.client import PPLS_BASE, EpaSession  # noqa: E402
from ev_pipeline.util import sha256_bytes  # noqa: E402


def main(reg: str, out_dir: str) -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with EpaSession() as s:
        _, raw = s.get_product_json(reg)
    (out / f"ppls_{reg}.json").write_bytes(raw)
    meta = {
        "queryRegNo": reg,
        "url": PPLS_BASE + reg,
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sha256": sha256_bytes(raw),
        "bytes": len(raw),
        "note": "Recorded live, unmodified. Used only by tests.",
    }
    (out / f"ppls_{reg}.meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.stdout.write(json.dumps(meta) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2]))
