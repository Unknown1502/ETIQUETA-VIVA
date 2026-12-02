"""Operator commands. There are NO default accounts: the first admin is created here with a password the operator supplies.

  python -m ev_service.cli create-admin --data-dir DIR --username NAME          (prompts for the password, or reads EV_ADMIN_PASSWORD)
  python -m ev_service.cli serve --data-dir DIR --guide-dir DIR [--host 127.0.0.1] [--port 8750] [--insecure-cookies]
  python -m ev_service.cli backup --data-dir DIR --out FILE.zip
  python -m ev_service.cli restore --data-dir DIR --from FILE.zip
"""

from __future__ import annotations

import argparse
import getpass
import os
import shutil
import sqlite3
import sys
import zipfile
from pathlib import Path

from ev_service import security
from ev_service.config import Settings
from ev_service.db import connect, migrate


def settings_from(ns: argparse.Namespace) -> Settings:
    root = Path(__file__).resolve().parents[2]
    return Settings(data_dir=Path(ns.data_dir), guide_dir=Path(getattr(ns, "guide_dir", None) or root / "data" / "guide" / "STGPL-2e-2024-12"),
                    g1_results=root / "reports" / "g1" / "FINAL-G1-RESULTS.json", secure_cookies=not getattr(ns, "insecure_cookies", False))


def backup(data_dir: Path, out: Path) -> None:
    """Consistent copy of the database (SQLite online backup API) plus published files and snapshots."""
    tmp = data_dir / "review.backup.db"
    src = sqlite3.connect(data_dir / "review.db")
    dst = sqlite3.connect(tmp)
    with dst:
        src.backup(dst)
    src.close()
    dst.close()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp, "review.db")
        for sub in ("published", "snapshots"):
            for p in sorted((data_dir / sub).rglob("*")) if (data_dir / sub).exists() else []:
                if p.is_file():
                    z.write(p, p.relative_to(data_dir).as_posix())
    tmp.unlink()


def restore(data_dir: Path, archive: Path) -> None:
    if (data_dir / "review.db").exists():
        raise SystemExit("refusing to restore over an existing review.db; move it away first")
    data_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            target = (data_dir / name).resolve()
            if data_dir.resolve() not in target.parents and target != data_dir.resolve():
                raise SystemExit(f"unsafe path in archive: {name}")
        z.extractall(data_dir)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="ev_service")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("create-admin")
    a.add_argument("--data-dir", required=True)
    a.add_argument("--username", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--data-dir", required=True)
    s.add_argument("--guide-dir")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8750)
    s.add_argument("--insecure-cookies", action="store_true", help="plain-http local development only")
    b = sub.add_parser("backup")
    b.add_argument("--data-dir", required=True)
    b.add_argument("--out", required=True)
    r = sub.add_parser("restore")
    r.add_argument("--data-dir", required=True)
    r.add_argument("--from", dest="src", required=True)
    ns = p.parse_args(argv)
    if ns.cmd == "create-admin":
        st = settings_from(ns)
        st.data_dir.mkdir(parents=True, exist_ok=True)
        con = connect(st.db_path)
        migrate(con, st.clock)
        pw = os.environ.get("EV_ADMIN_PASSWORD") or getpass.getpass("Admin password (min 12 characters): ")
        u = security.create_user(con, st, ns.username, pw, ["admin"], "operator-cli")
        sys.stdout.write(f"created admin {u.username}\n")
        return 0
    if ns.cmd == "serve":
        import uvicorn

        from ev_service.app import create_app

        uvicorn.run(create_app(settings_from(ns)), host=ns.host, port=ns.port, log_level="info")
        return 0
    if ns.cmd == "backup":
        backup(Path(ns.data_dir), Path(ns.out))
        sys.stdout.write(f"backup written to {ns.out}\n")
        return 0
    restore(Path(ns.data_dir), Path(ns.src))
    sys.stdout.write("restored\n")
    return 0


if __name__ == "__main__":
    shutil.get_terminal_size()  # keeps argparse help width stable under redirection
    raise SystemExit(main())
