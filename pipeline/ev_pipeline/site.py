"""Assemble the static site: worker app + published data + employer page. Deterministic given the same inputs.

  python -m ev_pipeline.site --published DIR --out DIR --base-url https://host/path

`build-info.json` lists the shell files the service worker precaches and a version derived from their content, so a changed file
changes the cache name and old caches are deleted on activate.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

from ev_pipeline.employer.cards import build_employer_page
from ev_pipeline.util import pretty_json, sha256_bytes

ROOT = Path(__file__).resolve().parents[2]
SHELL_SUFFIXES = {".html", ".js", ".css", ".svg", ".webmanifest"}


def shell_files(app_dir: Path) -> list[str]:
    out = []
    for p in sorted(app_dir.rglob("*")):
        rel = p.relative_to(app_dir).as_posix()
        if p.is_file() and not rel.startswith("tests/") and p.suffix in SHELL_SUFFIXES and rel not in ("sw.js", "build-info.json"):
            out.append(rel)
    return out


def build_site(published: Path, out: Path, base_url: str, app_dir: Path = ROOT / "app") -> dict[str, object]:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(app_dir, out, ignore=shutil.ignore_patterns("tests", "node_modules", "build-info.json"))
    data = out / "data"
    data.mkdir(parents=True, exist_ok=True)
    idx_path = published / "index.json"
    index = json.loads(idx_path.read_text(encoding="utf-8")) if idx_path.exists() else {"schemaVersion": "1.0.0", "products": [], "synthetic": False}
    if idx_path.exists():
        shutil.copy2(idx_path, data / "index.json")
        if (published / "packages").exists():
            shutil.copytree(published / "packages", data / "packages")
    files = shell_files(out)
    version = sha256_bytes("".join(f"{f}:{sha256_bytes((out / f).read_bytes())}" for f in files).encode())[:12]
    info = {"version": version, "files": ["./", *files], "builtFrom": "app/"}
    (out / "build-info.json").write_text(pretty_json(info), encoding="utf-8")
    employer = out / "employer"
    employer.mkdir(exist_ok=True)
    (employer / "index.html").write_text(build_employer_page(index, base_url), encoding="utf-8")
    return {"version": version, "files": len(files), "products": len(index.get("products", [])), "synthetic": bool(index.get("synthetic"))}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ev_pipeline.site")
    p.add_argument("--published", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--base-url", required=True)
    ns = p.parse_args(argv)
    sys.stdout.write(json.dumps(build_site(Path(ns.published), Path(ns.out), ns.base_url)) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
