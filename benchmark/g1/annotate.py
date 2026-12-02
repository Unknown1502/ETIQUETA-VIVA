"""Command line for the human annotation workflow. Run from the repository root.

  packages [reviewer-a|reviewer-b] [labelFileId ...]  create EMPTY packages (never overwrites human work)
  check <reviewer> <labelFileId>                      validate one package
  submit <reviewer> <labelFileId> --attest            freeze a package (requires the reviewer's attestation)
  adjudication-sheet                                  add rows for new disagreements/ambiguities (never edits filled rows)
  import                                              write gold/{label}.jsonl from submitted CSV + adjudication (only when resolvable)
  agreement                                           compute gold/agreement.json
  guide-export                                        write the guide verification CSV sheets (all reviewer columns blank)
  guide-import <csv> [<csv> ...]                      record decisions typed into those sheets
  select-b                                            record the reviewer-B label selection
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import annotation as AN  # noqa: E402
import gold as GD  # noqa: E402
import select_b as SB  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline.util import pretty_json  # noqa: E402


def _label(lid: str) -> dict:
    return next(l for l in AN.frozen_labels() if l["labelFileId"] == lid)


def cmd_packages(args: list[str]) -> int:
    reviewer = args[0] if args and args[0] in AN.REVIEWERS else "reviewer-a"
    ids = [a for a in args if a not in AN.REVIEWERS]
    labels = AN.frozen_labels()
    if reviewer == "reviewer-b" and not ids:
        ids = json.loads(SB.OUT.read_text(encoding="utf-8"))["selected"]
    for l in labels:
        if not ids or l["labelFileId"] in ids:
            sys.stdout.write(f"{reviewer} {l['labelFileId']}: {AN.make_package(reviewer, l)}\n")
    AN.record_templates()
    return 0


def cmd_check(args: list[str]) -> int:
    reviewer, lid = args[0], args[1]
    guide, _ = VD.load_guide()
    st = AN.load_package(reviewer, _label(lid), guide)
    e, p = VD.summarize_issues(st["issues"])
    sys.stdout.write(f"{lid} {reviewer}: status={st['status']} rows={len(st['rows'])} errors={e} pending={p}\n")
    for i in st["issues"][:60]:
        sys.stdout.write(f"  [{i['level']}] {i['code']}{' row ' + str(i['row']) if i['row'] else ''}: {i['message']}\n")
    return 0 if e == 0 and p == 0 else 1


def cmd_submit(args: list[str]) -> int:
    guide, _ = VD.load_guide()
    errs = AN.submit(args[0], _label(args[1]), guide, "--attest" in args)
    for x in errs:
        sys.stdout.write(f"REFUSED: {x}\n")
    sys.stdout.write("submitted\n" if not errs else "")
    return 1 if errs else 0


def cmd_adjudication_sheet(_: list[str]) -> int:
    ctx = VD.collect()
    if ctx["corpusProblems"]:
        sys.stdout.write("corpus problems: " + "; ".join(ctx["corpusProblems"]) + "\n")
        return 1
    items, ah, bh = [], {}, {}
    for lid, r in ctx["labels"].items():
        if r["a"]["status"] != "SUBMITTED":
            continue
        b_rows = r["b"]["rows"] if VD.b_ready(r) else None
        items += GD.pending_items(lid, r["a"]["rows"], b_rows)
        ah[lid] = GD.sha16(r["a"]["rows"])
        if b_rows is not None:
            bh[lid] = GD.sha16(b_rows)
    n = GD.sync_adjudication_sheet(items, ah, bh)
    sys.stdout.write(f"{len(items)} item(s) need adjudication; {n} new row(s) added to {GD.adj_path()}\n")
    return 0


def cmd_import(_: list[str]) -> int:
    ctx = VD.run_checks(VD.collect())
    wrote, held = 0, []
    for lid, g in ctx.get("goldExpected", {}).items():
        if g["rows"] is None:
            held.append(f"{lid}: {g['problems'][:2]}")
            continue
        AN.write_gold(lid, g["rows"])
        wrote += 1
    sys.stdout.write(f"gold written for {wrote} label(s); withheld for {len(held)}\n")
    for h in held[:30]:
        sys.stdout.write(f"  withheld {h}\n")
    return 0


def cmd_agreement(_: list[str]) -> int:
    ctx = VD.run_checks(VD.collect())
    ag = ctx["agreement"]
    AN.GOLD.mkdir(exist_ok=True)
    (AN.GOLD / "agreement.json").write_text(pretty_json(ag), encoding="utf-8")
    sys.stdout.write(f"agreement.json status={ag['status']} labels={len(ag['labelsDoubleAnnotated'])}\n")
    return 0


def cmd_guide_export(_: list[str]) -> int:
    from ev_pipeline.guide import review_csv as R

    d = AN.GUIDE_DIR
    ents = json.loads((d / "entries.json").read_text(encoding="utf-8"))["entries"]
    src = json.loads((d / "source.json").read_text(encoding="utf-8"))
    sys.stdout.write(json.dumps(R.export_sheets(ents, src, d / "verification")) + "\n")
    return 0


def cmd_guide_import(args: list[str]) -> int:
    from ev_pipeline.guide import review_csv as R

    res = R.import_sheets([Path(a) for a in args], AN.GUIDE_DIR / "entries.json")
    for e in res["errors"]:
        sys.stdout.write(f"REFUSED: {e}\n")
    sys.stdout.write(f"applied: {res['applied']}\n")
    return 1 if res["errors"] else 0


def main(argv: list[str]) -> int:
    cmds = {"packages": cmd_packages, "check": cmd_check, "submit": cmd_submit, "adjudication-sheet": cmd_adjudication_sheet, "import": cmd_import,
            "agreement": cmd_agreement, "pilot": lambda a: __import__("pilot_report").main(a), "guide-export": cmd_guide_export, "guide-import": cmd_guide_import, "select-b": lambda _: SB.main(), "validate": lambda a: VD.main(a)}
    if not argv or argv[0] not in cmds:
        sys.stdout.write(__doc__ or "")
        return 2
    return int(cmds[argv[0]](argv[1:]))


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
