"""Build the prebuilt real-source worker catalog from reports/release/source-candidates.

This command verifies all accepted evidence before replacing app/public/data. It never modifies the evidence packet or G1 corpus.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from ev_pipeline.release.accepted_catalog import build  # noqa: E402


def main() -> int:
    target = ROOT / "app" / "public" / "data"
    staged = ROOT / "app" / "public" / ".data-staged"
    if staged.exists():
        shutil.rmtree(staged)
    staged.mkdir(parents=True)
    result = build(ROOT, staged, review_dir=ROOT / "data" / "review-candidates")
    old = ROOT / "app" / "public" / ".data-previous"
    if old.exists():
        shutil.rmtree(old)
    if target.exists():
        target.replace(old)
    staged.replace(target)
    if old.exists():
        shutil.rmtree(old)
    sys.stdout.write(json.dumps(result, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
