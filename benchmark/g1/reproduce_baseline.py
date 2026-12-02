"""G1-A baseline reproduction: run the existing benchmark (`run.py`, unchanged) with its outputs redirected, then compare every
output byte for byte with the committed official results.

  python benchmark/g1/reproduce_baseline.py reports/g1/implementation/baseline

The committed files under benchmark/g1/results/ and reports/g1/ are never written: their SHA-256 is bound into published worker
packages. `validate.validate` is called with write=False so the human-status reports are not rewritten either.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(HERE))
import run as RUN  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

OFFICIAL_RESULTS = HERE / "results"
OFFICIAL_REPORTS = ROOT / "reports" / "g1"


def reproduce(out: Path) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    results_dir, reports_dir = out / "results", out / "reports"
    validate = VD.validate
    RUN.RESULTS, RUN.REPORTS = results_dir, reports_dir
    RUN.VD.validate = lambda write=True: validate(write=False)  # type: ignore[assignment]
    try:
        result = RUN.run()
    finally:
        RUN.RESULTS, RUN.REPORTS, RUN.VD.validate = OFFICIAL_RESULTS, OFFICIAL_REPORTS, validate  # type: ignore[assignment]
    pairs = [(results_dir / p.name, p) for p in sorted(OFFICIAL_RESULTS.iterdir()) if p.is_file()]
    pairs += [(reports_dir / n, OFFICIAL_REPORTS / n) for n in ("FINAL-G1-RESULTS.json", "FINAL-G1-REPORT.md")]
    comparison = []
    for new, old in pairs:
        a = new.read_bytes() if new.exists() else None
        b = old.read_bytes()
        comparison.append({"file": old.relative_to(ROOT).as_posix(), "officialSha256": sha256_bytes(b), "officialBytes": len(b),
                           "reproducedSha256": sha256_bytes(a) if a is not None else None, "reproducedBytes": len(a) if a is not None else None,
                           "identical": a == b})
    produced = sorted(p.name for p in results_dir.iterdir())
    summary = {"schemaVersion": "1.0.0", "stage": "G1-A", "runId": result["runId"], "decision": result["decision"],
               "filesCompared": len(comparison), "identical": sum(c["identical"] for c in comparison),
               "notInOfficial": [n for n in produced if not (OFFICIAL_RESULTS / n).exists()], "comparison": comparison}
    (out / "baseline-comparison.json").write_text(pretty_json(summary), encoding="utf-8", newline="\n")
    return summary


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        sys.stderr.write("usage: python benchmark/g1/reproduce_baseline.py <output-dir>\n")
        return 2
    s = reproduce(Path(argv[0]))
    sys.stdout.write(json.dumps({k: s[k] for k in ("runId", "decision", "filesCompared", "identical", "notInOfficial")}) + "\n")
    return 0 if s["identical"] == s["filesCompared"] and not s["notInOfficial"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
