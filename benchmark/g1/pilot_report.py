"""Pilot CLI: `python benchmark/g1/pilot_report.py [select|prepare|report|all]`. Writes reports/g1/pilot/*. Never writes gold or verdicts."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import annotation as AN  # noqa: E402
import pilot as P  # noqa: E402
import pilot_verdict as V  # noqa: E402
from pilot_md_analysis import error_md  # noqa: E402
from pilot_md_decision import decision_md  # noqa: E402
from pilot_md_selection import selection_md  # noqa: E402

from ev_pipeline.util import pretty_json  # noqa: E402


def full_covered() -> int | None:
    p = HERE.parents[1] / "reports" / "g1" / "FINAL-G1-RESULTS.json"
    if not p.exists():
        return None
    d = json.loads(p.read_text(encoding="utf-8"))
    return sum(v["covered"] for v in d.get("preliminaryDiagnosticNotGate", {}).values()) or None


def run_all(write_selection: bool = True) -> dict:
    inp = P.load_inputs()
    sel = P.select_pilot(inp["manifest"]["labels"])
    prep = P.prepare(sel)
    P.OUT.mkdir(parents=True, exist_ok=True)
    (P.OUT / "PILOT-SELECTION.md").write_text(selection_md(sel, prep), encoding="utf-8")
    probes = P.run_probe(sel, inp)
    g = P.GuideTokens(inp["entries"])
    cands = P.candidate_entries(probes, g)
    hs = P.human_status(sel, inp["entries"])
    gold, problems, agreement = P.gold_for_pilot(sel, inp["entries"])
    human = None
    if hs["complete"] and set(gold) == set(sel["labels"]) and not problems:
        human = human_metrics(sel, inp, gold, probes)
    cov = P.build_coverage(sel, inp, probes, hs, human, agreement, problems, cands)
    n_gold = P.export_gold_csv(sel, inp["entries"])
    n_ver = P.export_guide_sheet(cands, inp["entries"], inp["source"])
    cov["exports"] = {"goldRowsExported": n_gold, "guideCandidateRows": n_ver}
    v = V.verdict(cov)
    e = V.effort(sel, cov, full_covered(), n_ver)
    cov["machineVerdict"], cov["effortEstimate"] = v, e
    (P.OUT / "PILOT-COVERAGE.json").write_text(pretty_json(cov), encoding="utf-8")
    (P.OUT / "PILOT-ERROR-ANALYSIS.md").write_text(error_md(cov, probes, inp["entries"]), encoding="utf-8")
    (P.OUT / "PILOT-DECISION.md").write_text(decision_md(cov, sel, v, e), encoding="utf-8")
    return cov


def human_metrics(sel, inp, gold, probes):
    from ev_pipeline.run import process_label
    from ev_pipeline.pdf.extract import extract_pages

    es = {e["entryId"]: e["esSha256"] for e in inp["entries"]}
    usable = {e["entryId"] for e in inp["entries"] if e["pairing"] == "POSITIONAL_OK" and e.get("es") and not e.get("isTemplate")}
    pt, st, strict, hyp = {}, {}, {}, {}
    for lid in sel["labels"]:
        pdf = AN.CORPUS / "pdfs" / f"{lid}.pdf"
        res = process_label(pdf, lid, inp["entries"], inp["source"]["corpusVersion"])
        pt[lid] = {p.page: " ".join(l.text for l in p.lines) for p in extract_pages(pdf)}
        st[lid], strict[lid], hyp[lid] = res["statements"], res["strict"]["results"], res["hypothetical"]["results"]
    return P.compute_human_metrics(gold, pt, st, strict, hyp, es, usable)


def main(argv: list[str]) -> int:
    cov = run_all()
    sys.stdout.write(json.dumps({"labels": cov["selection"]["labels"], "machineVerdict": cov["machineVerdict"]["indicator"], "best": cov["machineVerdict"]["best"],
                                 "humanDependent": cov["humanDependent"]["status"]}) + "\nPILOT_DONE\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
