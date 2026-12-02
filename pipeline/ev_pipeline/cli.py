"""`ev` command line (docs/12 §2). Implemented: `guide build`, `bench g1`. Others return exit 2 'not implemented'.

Exit codes: 0 ok, 2 usage / not implemented, 3 network, 4 schema drift, 5 parse, 6 safety validator, 7 gate failed (NO_GO).
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SUBCOMMANDS = ("ppls", "labels", "guide", "segment", "match", "package", "audio", "bench", "refresh", "gold", "extract")
NOT_IMPLEMENTED = 2


def _load_bench() -> object:
    path = ROOT / "benchmark" / "g1" / "run.py"
    spec = importlib.util.spec_from_file_location("g1_run", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ev", description="Etiqueta Viva build-time pipeline")
    sub = p.add_subparsers(dest="cmd", metavar="{" + ",".join(SUBCOMMANDS) + "}")
    for name in SUBCOMMANDS:
        sp = sub.add_parser(name, help=f"{name} commands")
        sp.add_argument("args", nargs=argparse.REMAINDER)
    return p


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    ns = parser.parse_args(argv)
    if ns.cmd is None:
        parser.print_help()
        return NOT_IMPLEMENTED
    rest = ns.args
    if ns.cmd == "bench" and rest[:1] == ["g1"]:
        bench = _load_bench()
        return int(bench.main(rest[1:]))  # type: ignore[attr-defined]
    if ns.cmd == "gold":
        spec = importlib.util.spec_from_file_location("g1_annotate", ROOT / "benchmark" / "g1" / "annotate.py")
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.path.insert(0, str(ROOT / "benchmark" / "g1"))
        spec.loader.exec_module(mod)
        return int(mod.main(rest))
    if ns.cmd == "extract" and rest[:1] == ["report"]:
        from ev_pipeline.extract.report import main as extract_main

        return extract_main(rest[1:])
    if ns.cmd == "guide" and rest[:1] == ["build"]:
        from ev_pipeline.guide.build import write_corpus

        d = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
        res = write_corpus(d / "stgpl-2e.pdf", d)
        sys.stdout.write(f"entries={res['report']['entries']} status={res['status']}\n")
        return 0
    sys.stderr.write(f"ev {ns.cmd}: not implemented\n")
    return NOT_IMPLEMENTED


if __name__ == "__main__":
    raise SystemExit(main())
