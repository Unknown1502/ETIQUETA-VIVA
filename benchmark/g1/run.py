"""G1 benchmark runner (`ev bench g1`). Reproducible and offline: reads the frozen corpus, gold, audit and guide.

Gate rule: coverage and every coverage-derived metric are NOT COMPUTABLE unless `validate.py` reports that all required human
work is complete. In that case the decision is INCOMPLETE and no coverage number is written anywhere.

Writes: benchmark/g1/results/{g1-results.json, g1-report.md, extraction-*.json} and
        reports/g1/{FINAL-G1-REPORT.md, FINAL-G1-RESULTS.json, GOLD-ANNOTATION-STATUS.md, GUIDE-VERIFICATION-STATUS.md}.
No wall-clock value enters the result, so a run is byte-reproducible. Nothing here edits corpus, gold, audit or guide data.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(HERE))
import freeze as FZ  # noqa: E402
import metrics  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline import ENGINE_VERSION  # noqa: E402
from ev_pipeline.run import load_entries, process_label  # noqa: E402
from ev_pipeline.util import canonical_json, pretty_json, sha256_bytes, sha256_text  # noqa: E402

CORPUS = HERE / "corpus"
GOLD = HERE / "gold"
AUDIT = HERE / "audit" / "audit.jsonl"
RESULTS = HERE / "results"
REPORTS = ROOT / "reports" / "g1"
GUIDE = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
COVERED_SECTIONS = ("SIGNAL", "KOOROC", "RUP", "MISUSE", "FIRST_AID", "PRECAUTIONARY", "PPE", "ENV", "PHYSCHEM", "STORAGE")


def load_gold(label_ids: list[str]) -> dict[str, list[dict[str, Any]]]:
    gold: dict[str, list[dict[str, Any]]] = {}
    for lid in label_ids:
        p = GOLD / f"{lid}.jsonl"
        if p.exists():
            gold[lid] = [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    return gold


def load_audit() -> dict[tuple[str, str], dict[str, Any]]:
    if not AUDIT.exists():
        return {}
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for line in AUDIT.read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[(r["labelFileId"], r["statementId"])] = r
    return out


def run(regression: bool = False) -> dict[str, Any]:
    probs = FZ.check(CORPUS)
    if probs:
        raise SystemExit("corpus integrity check failed; refusing to run: " + "; ".join(probs))
    manifest_bytes = (CORPUS / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    labels = manifest["labels"]
    ids = [l["labelFileId"] for l in labels]
    entries, source = load_entries(GUIDE)
    corpus_version = source["corpusVersion"]
    es_by_entry = {e["entryId"]: e["esSha256"] for e in entries}

    val = VD.validate(write=True)  # also writes GOLD-ANNOTATION-STATUS.md and GUIDE-VERIFICATION-STATUS.md
    annotation_complete = bool(val["complete"])
    gold = load_gold(ids) if annotation_complete else {}
    gold_sha = sha256_bytes(b"".join(canonical_json(gold[i]).encode() for i in sorted(gold))) if gold else None
    audit = load_audit()

    RESULTS.mkdir(parents=True, exist_ok=True)
    per_label: dict[str, dict[str, Any]] = {}
    prelim: dict[str, dict[str, Any]] = {}
    sec_diag: dict[str, dict[str, int]] = {}
    unmatched: Counter[str] = Counter()
    accepted_ids: dict[str, list[tuple[str, ...]]] = {}
    accepted_matches: dict[str, list[dict[str, Any]]] = {}
    failures: list[dict[str, Any]] = []
    labels_meta = {l["labelFileId"]: l for l in labels}
    for l in labels:
        lid = l["labelFileId"]
        pdf = CORPUS / "pdfs" / f"{lid}.pdf"
        try:
            res = process_label(pdf, lid, entries, corpus_version)
        except Exception as exc:  # noqa: BLE001 - recorded as a processing failure, never swallowed
            failures.append({"labelFileId": lid, "error": repr(exc)})
            continue
        (RESULTS / f"extraction-{lid}.json").write_text(pretty_json({k: res[k] for k in ("labelFileId", "labelSha256", "pages", "pageClasses", "signalWordOnLabel", "sectionInstances", "statements", "summary")}), encoding="utf-8")
        strict = res["strict"]["results"]
        accepted_ids[lid] = [tuple(r["statementIds"]) for r in strict if r["status"] in metrics.MATCHED]
        accepted_matches[lid] = [r for r in strict if r["status"] in metrics.MATCHED]
        for r in strict:
            unmatched[r["status"]] += len(r["statementIds"])
        hyp_ids = {sid for r in res["hypothetical"]["results"] if r["status"].startswith("HYPOTHETICAL") for sid in r["statementIds"]}
        n_hyp = 0
        for st in res["statements"]:
            if st["section_id"] in COVERED_SECTIONS:
                d = sec_diag.setdefault(st["section_id"], {"segmented": 0, "hypothetical": 0})
                d["segmented"] += 1
                if st["statement_id"] in hyp_ids:
                    d["hypothetical"] += 1
                    n_hyp += 1
        prelim[lid] = {"covered": res["summary"]["coveredSectionStatements"], "hypotheticalStatements": n_hyp, "hypothetical": res["summary"]["hypotheticalStatuses"], "strict": res["summary"]["strictStatuses"]}
        if annotation_complete and lid in gold:
            per_label[lid] = metrics.label_metrics(gold[lid], res["statements"], strict, es_by_entry)

    if annotation_complete:
        agg = metrics.aggregate(per_label, labels_meta, audit, accepted_ids, set(gold), set(ids), True)
    else:
        agg = metrics.not_computable(sum(len(v) for v in accepted_ids.values()), val["reasons"])
    if failures:
        agg["decision"], agg["decisionReasons"] = "INCOMPLETE", [*agg["decisionReasons"], f"{len(failures)} label(s) failed to process"]
    per_section: dict[str, dict[str, int]] = {}
    for lid, rows in gold.items():
        flags = per_label.get(lid, {}).get("perGold", {})
        for g in rows:
            s = per_section.setdefault(g["section"], {"eligible": 0, "matched": 0})
            s["eligible"] += 1
            s["matched"] += 1 if flags.get(g["goldId"]) else 0
    manifest_sha = sha256_bytes(manifest_bytes)
    verified = sum(1 for e in entries if e["verification"]["status"] == "VERIFIED")
    run_id = sha256_text(f"{manifest_sha}|{gold_sha}|{ENGINE_VERSION}|{corpus_version}|{verified}")[:16]
    dw = sum(1 for lid, rec in val.get("labels", {}).items() if (rec["a"].get("label_review") or {}).get("signal_word_on_label") in ("DANGER", "WARNING"))
    result = {
        "schemaVersion": "1.0.0", "runId": run_id, "datasetVersion": "g1-" + manifest["createdAt"][:10],
        "corpusManifestSha256": manifest_sha, "corpusFreezeSha256": json.loads((CORPUS / "FROZEN.json").read_text(encoding="utf-8"))["contentSha256"],
        "goldSha256": gold_sha, "engineVersion": ENGINE_VERSION, "corpusVersion": corpus_version, "guideSourceSha256": source["sha256"],
        "guideVerifiedEntries": verified, "guideEntriesTotal": len(entries), "labelsInCorpus": len(ids), "labelsWithGold": len(gold),
        "annotationComplete": annotation_complete, "annotationReasons": val["reasons"], "humanSignalWordDangerWarning": dw,
        "processingFailures": failures,
        "perLabel": {k: {kk: vv for kk, vv in v.items() if kk != "perGold"} for k, v in sorted(per_label.items())},
        "perSection": dict(sorted(per_section.items())),
        "unmatchedStatusCounts": dict(sorted(unmatched.items())),
        "preliminaryDiagnosticNotGate": prelim, "preliminaryDiagnosticBySectionNotGate": dict(sorted(sec_diag.items())),
        "checks": [{k: c[k] for k in ("id", "title", "status", "detail")} for c in val["checks"]],
        **agg,
    }
    (RESULTS / "accepted-matches.json").write_text(pretty_json({"runId": run_id, "matches": accepted_matches}), encoding="utf-8")
    (RESULTS / "g1-results.json").write_text(pretty_json(result), encoding="utf-8")
    (RESULTS / "g1-report.md").write_text(report(result, labels_meta), encoding="utf-8")
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "FINAL-G1-RESULTS.json").write_text(pretty_json(result), encoding="utf-8")
    (REPORTS / "FINAL-G1-REPORT.md").write_text(report(result, labels_meta), encoding="utf-8")
    return result


def pct(x: float | None) -> str:
    return "NOT COMPUTABLE" if x is None else f"{100 * x:.1f}%"


def report(r: dict[str, Any], meta: dict[str, dict[str, Any]]) -> str:
    m = r["metrics"]
    prelim = r["preliminaryDiagnosticNotGate"]
    n_hyp = sum(v["hypotheticalStatements"] for v in prelim.values())
    covered = sum(v["covered"] for v in prelim.values())
    secd = r["preliminaryDiagnosticBySectionNotGate"]
    nc = "NOT COMPUTABLE"
    zero_note = " (0 because no match was accepted: this is not evidence of safety)" if m["acceptedMatches"] == 0 else ""
    audit_line = ("**PENDING**" if m["acceptedMatches"] > 0 and not r["auditComplete"] else
                  "not applicable: no match was accepted, so nothing exists to audit" if m["acceptedMatches"] == 0 else "complete") + f" (accepted matches: {m['acceptedMatches']})"
    L = [
        "# FINAL G1 report", "",
        f"## Decision: **{r['decision']}**", "",
        *[f"- {x}" for x in r["decisionReasons"]], "",
        "This report states only what was measured or recorded. Every item that needs a person is marked PENDING.", "",
        "## Required conditions", "", "| Condition | Status |", "|---|---|",
        f"| 20 real EPA labels, frozen corpus intact | {next((c['status'] for c in r['checks'] if c['id'] == 'corpus-frozen'), 'unknown')} |",
        f"| At least 10 DANGER/WARNING labels (human-recorded) | {next((c['status'] for c in r['checks'] if c['id'] == 'signal-words'), 'unknown')} ({r['humanSignalWordDangerWarning']} recorded so far) |",
        f"| Gold annotation of all 20 labels, pages and statements | {next((c['status'] for c in r['checks'] if c['id'] in ('a-submitted',)), 'unknown')} ({r['labelsWithGold']} of {r['labelsInCorpus']} labels have gold) |",
        f"| Independent reviewer B and agreement | {next((c['status'] for c in r['checks'] if c['id'] == 'reviewer-b'), 'unknown')} |",
        f"| Adjudication of disagreements | {next((c['status'] for c in r['checks'] if c['id'] == 'adjudication'), 'unknown')} |",
        f"| Guide entries relied on are human-verified | {next((c['status'] for c in r['checks'] if c['id'] == 'guide-verified'), 'unknown')}; {r['guideVerifiedEntries']} of {r['guideEntriesTotal']} entries verified |",
        f"| Human audit of every accepted match | {audit_line} |",
        "| Coverage >= 60%, 0 critical/negation/number-unit/template errors | " + (nc if m["coverage"] is None else pct(m["coverage"])) + " |", "",
        "## Metrics (denominator = every human-identified eligible statement, including parser misses)", "",
        "| Metric | Value |", "|---|---|",
        f"| Gold eligible statements | {m['goldEligible'] if m['goldEligible'] else nc} |",
        f"| Extraction recall | {pct(m['extractionRecall'])} |",
        f"| Matching coverage, micro (gate) | {pct(m['coverage'])} |",
        f"| Matching coverage, macro (mean of per-label) | {pct(m['macroCoverage'])} |",
        f"| Attainable ceiling | {pct(m['attainableCeiling'])} |",
        f"| Accepted-match precision | {pct(m['precision'])} |",
        f"| Danger/Warning subset coverage | {pct(m['dangerWarningCoverage'])} |",
        f"| Accepted matches | {m['acceptedMatches']} |",
        f"| Critical errors | {m['criticalErrors']}{zero_note} |",
        f"| Negation errors | {m['negationErrors']}{zero_note} |",
        f"| Number/unit errors | {m['numberUnitErrors']}{zero_note} |",
        f"| Template errors | {m['templateErrors']}{zero_note} |",
        f"| 95% CI (label bootstrap, reported only) | {r['ci95'] if r['ci95'] else nc} |", "",
        "## Unmatched statement counts (strict matching, all 20 labels, parser statements)", "",
        "| Status | Statements |", "|---|---|", *[f"| {k} | {v} |" for k, v in r["unmatchedStatusCounts"].items()], "",
        "## Preliminary automated diagnostic (NOT a gate result)", "",
        "No human gold exists unless annotation is complete, so these use the parser's own statement list as the denominator.",
        "They cannot count statements the parser failed to extract, which the gate requires.", "",
        f"- Statements the segmenter placed in guide-covered sections: {covered}",
        f"- Statements that would exactly match an *unverified* guide entry if it were verified (hypothetical, no Spanish emitted): {n_hyp}"
        + (f" ({100 * n_hyp / covered:.1f}%)" if covered else ""),
        "- Strict matching (verified entries only) accepts: " + str(sum(v["strict"].get(k, 0) for v in prelim.values() for k in metrics.MATCHED)),
        "- Caveat: the segmented count can include text swept into a covered section, and it excludes parser misses and flagged guide pairs.", "",
        "| Section | Segmented | Hypothetical match | Share |", "|---|---|---|---|",
        *[f"| {k} | {v['segmented']} | {v['hypothetical']} | {100 * v['hypothetical'] / v['segmented']:.1f}% |" for k, v in secd.items()], "",
        "## Per label (gold-based)", "",
        *( ["| Label | Gold | Matched | Coverage |", "|---|---|---|---|", *[f"| {k} | {v['goldEligible']} | {v['matchedCorrect']} | {pct(v['matchedCorrect'] / v['goldEligible']) if v['goldEligible'] else nc} |" for k, v in r["perLabel"].items()]] if r["perLabel"] else ["_NOT COMPUTABLE: gold annotation is incomplete._"]), "",
        "## Per section (gold-based)", "",
        *( ["| Section | Gold | Matched |", "|---|---|---|", *[f"| {k} | {v['eligible']} | {v['matched']} |" for k, v in r["perSection"].items()]] if r["perSection"] else ["_NOT COMPUTABLE._"]), "",
        "## Safety statement", "",
        "No claim about translation safety is made. " + ("No translation was accepted, so no safety property was exercised on label data. The corpus-wide negation, number and ambiguity tests in `pipeline/tests` exercise the matcher logic on the guide text with entries treated as verified in memory only; they are not evidence about accepted output." if m["acceptedMatches"] == 0 else "Accepted output is covered by the human audit above."), "",
        f"Run `{r['runId']}`, engine {r['engineVersion']}, guide corpus {r['corpusVersion']}. Re-run: `python benchmark/g1/run.py` (offline).",
    ]
    return "\n".join(L) + "\n"


def main(argv: list[str]) -> int:
    r = run("--regression" in argv)
    sys.stdout.write(json.dumps({"decision": r["decision"], "reasons": r["decisionReasons"], "annotationComplete": r["annotationComplete"], "metrics": r["metrics"]}) + "\n")
    return 7 if r["decision"] == "NO_GO" else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
