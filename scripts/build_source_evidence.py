"""Build statement-level source evidence for the accepted Paraquat packet (N2).

  python scripts/build_source_evidence.py

Writes data/source-evidence/087290-00035-20220824/ (evidence.json, crops/en, crops/es, pages). It reads the frozen G1 corpus PDF and
the accepted packet without modifying them, and does not touch the worker catalog (app/public/data).
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from ev_pipeline.evidence.build import build_paraquat  # noqa: E402

TARGET = ROOT / "data" / "source-evidence" / "087290-00035-20220824"


def _images(base: Path) -> dict[str, str]:
    return {p.relative_to(base).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(base.rglob("*.png"))}


def main() -> int:
    staged = TARGET.parent / ".staged-087290-00035-20220824"
    if staged.exists():
        shutil.rmtree(staged)
    manifest = build_paraquat(ROOT, staged)
    if TARGET.exists():
        # Existing crops and page images are evidence: never rewritten. The rebuild must reproduce them byte for byte; only the
        # manifest (evidence.json) may change.
        existing, rebuilt = _images(TARGET), _images(staged)
        if existing != rebuilt:
            changed = sorted(k for k in existing.keys() | rebuilt.keys() if existing.get(k) != rebuilt.get(k))
            sys.stderr.write(f"refusing to replace evidence: {len(changed)} image files would change, e.g. {changed[:5]}\n")
            shutil.rmtree(staged)
            return 1
        (staged / "evidence.json").replace(TARGET / "evidence.json")
        shutil.rmtree(staged)
        images = "preserved"
    else:
        staged.replace(TARGET)
        images = "created"
    sys.stdout.write(json.dumps({"out": TARGET.relative_to(ROOT).as_posix(), "counts": manifest["counts"], "images": images,
                                 "imageFiles": len(_images(TARGET)), "manifestSha256": manifest["manifestSha256"]}, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
