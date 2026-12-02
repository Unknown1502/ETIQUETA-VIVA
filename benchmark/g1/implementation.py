"""G1 implementation benchmark (stages G1-B to G1-E). Runs the frozen 20-label corpus through a chosen segmentation rule set and the
unchanged deterministic matcher, then writes machine diagnostics, the unmatched / ambiguous / rejected reports, a provenance record
for every proposed match, a safety report and the machine-enforced gate status, into its own output directory.

  python benchmark/g1/implementation.py seg-v2 reports/g1/implementation/seg-v2

It never writes benchmark/g1/results, the official reports/g1/*.json|md, gold, audit, annotation packages or Guide data, and no
wall-clock value enters an output (re-running on unchanged inputs gives identical bytes).

Every machine share here uses the PARSER's statement list as denominator and counts HYPOTHETICAL matches against UNVERIFIED Guide
entries. That is a diagnostic, not the G1 gate metric: the gate denominator is every statement a human finds in the PDF, including
parser misses, and only human-verified entries can match (docs/16 §3, §5).
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(HERE))
import freeze as FZ  # noqa: E402
import gate as GATE  # noqa: E402
import metrics  # noqa: E402
import validate as VD  # noqa: E402

from ev_pipeline import ENGINE_NAME, ENGINE_VERSION  # noqa: E402
from ev_pipeline.extract.lang import detect_language  # noqa: E402
from ev_pipeline.match.index import guide_key  # noqa: E402
from ev_pipeline.match.normalize import es_neg_count, key, neg_count, numbers  # noqa: E402
from ev_pipeline.run import load_entries, process_label  # noqa: E402
from ev_pipeline.segment.sections import COVERED  # noqa: E402
from ev_pipeline.segment.statements import SEG_V1, SEG_V2  # noqa: E402
from ev_pipeline.util import pretty_json, sha256_bytes  # noqa: E402

RULESETS = {SEG_V1.version: SEG_V1, SEG_V2.version: SEG_V2}
CORPUS = HERE / "corpus"
GUIDE = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
NORMALIZATION = "norm-v1 (ev_pipeline.match.normalize.key, unchanged)"
PPE_TERMS = ("glove", "goggle", "respirator", "shirt", "pants", "shoes", "socks", "coverall", "apron", "eyewear", "face shield", "footwear",
             "headgear", "chemical-resistant", "protective")
PHONE = re.compile(r"\b(?:1[-\s.])?\(?\d{3}\)?[-\s.]\d{3}[-\s.]\d{4}\b")
TIME_TERMS = re.compile(r"\b(minutes?|hours?|days?|weeks?|re-?entry|restricted[- ]entry|rei)\b", re.I)
REQUIRED_PROVENANCE = ("sourceLabelId", "sourceDocumentId", "sourceDocumentSha256", "physicalPage", "physicalPageIndex", "englishSourceText",
                       "guideEntryIds", "guideEnglishText", "guideSpanishText", "guideEsSha256", "guideSourcePdfSha256", "guideEntriesSha256",
                       "matchMethod", "matcherVersion", "segmentationRules", "candidateStatus", "evidence")


def _csv(rows: list[dict[str, Any]], fields: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n", extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v) for k, v in r.items()})
    return buf.getvalue()


def _share(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def _provenance(lid: str, res: dict[str, Any], result: dict[str, Any], by_id: dict[str, dict[str, Any]], entries: dict[str, dict[str, Any]],
                source: dict[str, Any], entries_sha: str, rules_version: str) -> dict[str, Any]:
    sts = [by_id[s] for s in result["statementIds"]]
    first = sts[0]
    block_sizes = Counter(s["block_id"] for s in res["statements"])
    if any("route-prefix-split" in s["ops"] for s in sts):
        granularity = "LINE_SHARED_WITH_ROUTE_HEADER"
    elif all(block_sizes[s["block_id"]] == 1 for s in sts):
        granularity = "STATEMENT"
    else:
        granularity = "BLOCK"  # the block holds other sentences too; sentence offsets are not tracked (docs/09)
    bbox = [min(s["bbox"][0] for s in sts), min(s["bbox"][1] for s in sts), max(s["bbox"][2] for s in sts), max(s["bbox"][3] for s in sts)]
    if len({s["page"] for s in sts}) > 1:
        evidence: dict[str, Any] = {"status": "UNAVAILABLE", "reason": "statement spans more than one page", "bbox": None}
    else:
        evidence = {"status": "OK", "bbox": bbox, "granularity": granularity, "sourceLines": [l for s in sts for l in s["lines"]]}
    refs = [entries[e] for e in result["entryRefs"]]
    printed = res["printedPages"].get(str(first["page"]))
    rec = {
        "candidateId": f"{lid}:{'+'.join(result['statementIds'])}",
        "candidateStatus": "PROPOSED_UNVERIFIED",  # the Guide entry is not human-verified; this is never an accepted match
        "sourceLabelId": lid, "sourceDocumentId": lid, "sourceDocumentKind": "PPLS_LABEL_FILE",
        "sourceDocumentSha256": res["labelSha256"], "sourceDocumentBytes": res["bytes"],
        "physicalPage": first["page"], "physicalPageIndex": first["page"] - 1,
        "printedPage": printed, "printedPageStatus": "DETECTED" if printed is not None else "NOT_DETECTED",
        "section": first["section_id"], "route": first["route"], "statementIds": result["statementIds"],
        "englishSourceText": " ".join(s["raw_text"] for s in sts),
        "statementConfidence": sorted({s["confidence"] for s in sts}), "segmentationOps": sorted({o for s in sts for o in s["ops"]}),
        "guideEntryIds": result["entryRefs"], "guideEnglishText": refs[0]["en"], "guideEnSha256": refs[0]["enSha256"],
        "guideSpanishText": refs[0]["es"], "guideEsSha256": refs[0]["esSha256"],
        "guideSection": refs[0]["section"], "guidePage": refs[0]["page"], "guideEdition": refs[0].get("edition", source.get("edition")),
        "guideVerification": sorted({e["verification"]["status"] for e in refs}), "guidePairing": sorted({str(e.get("pairing")) for e in refs}),
        "guideSourcePdfSha256": source["sha256"], "guideEntriesSha256": entries_sha, "guideCorpusVersion": source["corpusVersion"],
        "matchMethod": "EXACT_SPAN" if result["status"].endswith("SPAN") else "EXACT", "matcherVersion": f"{ENGINE_NAME} {ENGINE_VERSION}",
        "normalization": NORMALIZATION, "segmentationRules": rules_version, "guards": result["guards"], "evidence": evidence,
    }
    rec["provenanceMissing"] = [k for k in REQUIRED_PROVENANCE if rec.get(k) in (None, "", [])]
    return rec


def _safety(rec: dict[str, Any]) -> dict[str, Any]:
    en, gen, es = rec["englishSourceText"], rec["guideEnglishText"], rec["guideSpanishText"]
    sk, gk = key(en), guide_key(gen)
    low = sk.lower()
    flags = {
        "negation": bool(neg_count(sk)), "numbers": bool(numbers(sk)), "phone": bool(PHONE.search(en)), "timePeriod": bool(TIME_TERMS.search(en)),
        "ppe": any(t in low for t in PPE_TERMS), "firstAidRoute": rec["section"] == "FIRST_AID", "restrictedUse": rec["section"] == "RUP",
    }
    checks = {
        "negationEqual": neg_count(sk) == neg_count(gk), "numbersEqual": numbers(sk) == numbers(gk),
        "numbersInSpanish": all(n in es for n in numbers(gen)), "guardsAllPass": all(v != "fail" for v in rec["guards"].values()),
        "spanishShowsNegationWhenEnglishDoes": (not neg_count(gk)) or es_neg_count(es) > 0,
    }
    return {"candidateId": rec["candidateId"], "section": rec["section"], "flags": flags, "checks": checks,
            "violations": [k for k, v in checks.items() if not v]}


def run(rules_version: str, out: Path) -> dict[str, Any]:
    rules = RULESETS[rules_version]
    problems = FZ.check(CORPUS)
    manifest_bytes = (CORPUS / "manifest.json").read_bytes()
    manifest = json.loads(manifest_bytes)
    entries_list, source = load_entries(GUIDE)
    entries_sha = sha256_bytes((GUIDE / "entries.json").read_bytes())
    entries = {e["entryId"]: e for e in entries_list}
    flagged_keys = {guide_key(e["en"]): e["entryId"] for e in entries_list if e.get("en") and e.get("pairing") != "POSITIONAL_OK"}
    guide_pinned = sha256_bytes((GUIDE / "stgpl-2e.pdf").read_bytes()) == source["sha256"]
    human = VD.validate(write=False)
    pdf_ok = all(sha256_bytes((CORPUS / "pdfs" / f"{l['labelFileId']}.pdf").read_bytes()) == l["sha256"] for l in manifest["labels"])

    per_label, per_section = [], defaultdict(lambda: Counter())
    unmatched, ambiguous, rejected, proposed, safety, unreadable = [], [], [], [], [], []
    totals: Counter[str] = Counter()
    method: Counter[str] = Counter()
    unique_texts: set[str] = set()
    failures = []
    for lab in manifest["labels"]:
        lid = lab["labelFileId"]
        try:
            res = process_label(CORPUS / "pdfs" / f"{lid}.pdf", lid, entries_list, source["corpusVersion"], rules)
        except Exception as exc:  # noqa: BLE001 - recorded, never swallowed
            failures.append({"labelFileId": lid, "error": repr(exc)})
            continue
        by_id = {s["statement_id"]: s for s in res["statements"]}
        strict = {sid: r for r in res["strict"]["results"] for sid in r["statementIds"]}
        hyp = {sid: r for r in res["hypothetical"]["results"] for sid in r["statementIds"]}
        covered = [s for s in res["statements"] if s["section_id"] in COVERED]
        lc: Counter[str] = Counter()
        for s in res["statements"]:
            lc["statements"] += 1
            lc["unparsed"] += s["role"] == "UNPARSED"
        for s in covered:
            h, st = hyp[s["statement_id"]], strict[s["statement_id"]]
            lc["covered"] += 1
            per_section[s["section_id"]]["covered"] += 1
            if st["status"] in metrics.MATCHED:
                lc["strictAccepted"] += 1
            lang = detect_language(s["raw_text"])
            lc["labelPrintedSpanish"] += lang == "es"
            if h["status"].startswith("HYPOTHETICAL"):
                lc["proposed"] += 1
                per_section[s["section_id"]]["proposed"] += 1
                method[h["status"]] += 1
                unique_texts.add(key(s["raw_text"]))
                continue
            row = {"labelFileId": lid, "statementId": s["statement_id"], "page": s["page"], "section": s["section_id"], "role": s["role"],
                   "status": h["status"], "reason": h["reason"], "confidence": s["confidence"], "ops": s["ops"], "detectedLanguage": lang,
                   "englishText": s["raw_text"]}
            unmatched.append(row)
            lc[h["status"]] += 1
            per_section[s["section_id"]][h["status"]] += 1
            if h["status"] == "UNMATCHED_AMBIGUOUS":
                ambiguous.append({**row, "kind": "GUIDE_AMBIGUOUS", "entryIds": h["entryRefs"]})
            elif key(s["raw_text"]) in flagged_keys:
                ambiguous.append({**row, "kind": "EQUALS_FLAGGED_ENTRY_PAIRING_UNCONFIRMED", "entryIds": [flagged_keys[key(s["raw_text"])]]})
            if h["status"] in ("UNMATCHED_GUARD_FAILED", "UNMATCHED_PARTIAL"):
                rejected.append({**row, "guards": h["guards"], "rule": "guard" if h["status"] == "UNMATCHED_GUARD_FAILED" else "no-substring"})
        for r in res["hypothetical"]["results"]:
            if r["status"].startswith("HYPOTHETICAL") and by_id[r["statementIds"][0]]["section_id"] in COVERED:
                rec = _provenance(lid, res, r, by_id, entries, source, entries_sha, rules_version)
                proposed.append(rec)
                safety.append(_safety(rec))
        kinds = Counter(v["kind"] for v in res["textLayer"].values())
        for p, v in sorted(res["textLayer"].items(), key=lambda kv: int(kv[0])):
            if v["kind"] != "TEXT":
                unreadable.append({"labelFileId": lid, "page": int(p), "kind": v["kind"], "cidRatio": v["cidRatio"], "chars": v["chars"]})
        detected = sorted({i["sectionId"] for i in res["sectionInstances"]} & set(COVERED))
        per_label.append({
            "labelFileId": lid, "pdfSha256": res["labelSha256"], "pages": res["pages"], "unreadablePages": sum(n for k, n in kinds.items() if k != "TEXT"),
            "statements": lc["statements"], "unparsedRecords": lc["unparsed"], "coveredStatements": lc["covered"], "proposedMatches": lc["proposed"],
            "machineShare": _share(lc["proposed"], lc["covered"]), "strictAccepted": lc["strictAccepted"], "unmatchedNoEntry": lc["UNMATCHED_NO_ENTRY"],
            "unmatchedPartial": lc["UNMATCHED_PARTIAL"], "ambiguous": lc["UNMATCHED_AMBIGUOUS"], "guardFailed": lc["UNMATCHED_GUARD_FAILED"],
            "labelPrintedSpanishSegments": lc["labelPrintedSpanish"], "printedPagesDetected": len(res["printedPages"]),
            "parserSignalWord": res["signalWordOnLabel"], "coveredSectionsDetected": detected,
            "coveredSectionsNotDetected": [s for s in COVERED if s not in detected],  # not detected by the parser; not proof of absence
        })
        for k in ("statements", "unparsed", "covered", "proposed", "strictAccepted", "labelPrintedSpanish", "UNMATCHED_NO_ENTRY",
                  "UNMATCHED_PARTIAL", "UNMATCHED_AMBIGUOUS", "UNMATCHED_GUARD_FAILED"):
            totals[k] += lc[k]

    prov_missing = Counter(k for r in proposed for k in r["provenanceMissing"])
    viol = Counter(v for s in safety for v in s["violations"])
    flag_counts = Counter(k for s in safety for k, v in s["flags"].items() if v)
    accepted = totals["strictAccepted"]
    facts = {"corpusIntact": not problems and pdf_ok, "guidePinned": guide_pinned, "humanWorkComplete": bool(human["complete"]),
             "auditComplete": accepted == 0, "criticalErrors": 0, "negationErrors": 0, "templateErrors": 0,
             "coverage": None, "coverageSource": "NOT_COMPUTABLE_NO_HUMAN_GOLD", "provenanceComplete": accepted == 0, "reproduced": None}
    summary = {
        "schemaVersion": "1.0.0", "kind": "G1 implementation benchmark (machine diagnostic; not the G1 gate metric)",
        "segmentationRules": rules_version, "matcher": f"{ENGINE_NAME} {ENGINE_VERSION}", "normalization": NORMALIZATION,
        "inputs": {"corpusManifestSha256": sha256_bytes(manifest_bytes), "corpusIntegrityProblems": problems, "allPdfsMatchManifest": pdf_ok,
                   "guidePdfSha256": source["sha256"], "guidePinned": guide_pinned, "guideEntriesSha256": entries_sha,
                   "guideCorpusVersion": source["corpusVersion"], "guideEntries": len(entries_list),
                   "guideVerifiedEntries": sum(1 for e in entries_list if e["verification"]["status"] == "VERIFIED")},
        "processingFailures": failures,
        "totals": {"labels": len(per_label), "statements": totals["statements"], "unparsedRecords": totals["unparsed"],
                   "coveredStatements": totals["covered"], "proposedMatchStatements": totals["proposed"],
                   "proposedMatchResults": len(proposed), "proposedUniqueNormalizedTexts": len(unique_texts),
                   "machineShare": _share(totals["proposed"], totals["covered"]),
                   "unmatchedNoEntry": totals["UNMATCHED_NO_ENTRY"], "unmatchedPartialRejected": totals["UNMATCHED_PARTIAL"],
                   "ambiguous": totals["UNMATCHED_AMBIGUOUS"], "guardFailedRejected": totals["UNMATCHED_GUARD_FAILED"],
                   "equalsFlaggedEntry": sum(1 for a in ambiguous if a["kind"].startswith("EQUALS_FLAGGED")),
                   "labelPrintedSpanishSegmentsInDenominator": totals["labelPrintedSpanish"],
                   "strictAcceptedMatches": accepted, "unreadablePages": len(unreadable)},
        "machineShareDefinition": "proposedMatchStatements / coveredStatements: covered = parser statements (STATEMENT or HEADER rows) in a "
                                  "guide-covered section; proposed = statements in a HYPOTHETICAL_EXACT or HYPOTHETICAL_EXACT_SPAN result against a "
                                  "cleanly paired but UNVERIFIED Guide entry. Occurrence-level (each repeated occurrence counts once per occurrence, "
                                  "as docs/16 §3 does for gold). Parser misses and text on unreadable pages are not in this denominator.",
        "methodBreakdown": dict(sorted(method.items())),
        "perSection": {k: {**dict(v), "machineShare": _share(v["proposed"], v["covered"])} for k, v in sorted(per_section.items())},
        "provenance": {"proposedRecords": len(proposed), "complete": sum(1 for r in proposed if not r["provenanceMissing"]),
                       "missingByField": dict(sorted(prov_missing.items())),
                       "printedPageDetected": sum(1 for r in proposed if r["printedPage"] is not None),
                       "evidenceGranularity": dict(sorted(Counter(r["evidence"].get("granularity", r["evidence"]["status"]) for r in proposed).items()))},
        "safety": {"proposedChecked": len(safety), "violations": dict(sorted(viol.items())), "criticalDetailFlags": dict(sorted(flag_counts.items())),
                   "note": "Checks on PROPOSED (unverified, hypothetical) candidates. None is accepted; strict mode accepts only human-verified entries."},
        "gatePreliminary": {**GATE.evaluate(facts), "facts": facts,
                            "note": "reproduced is null until a second run is compared (finalize step); the decision cannot be PASS without human work."},
        "humanWork": {"complete": bool(human["complete"]), "checks": [{k: c[k] for k in ("id", "status")} for c in human["checks"]]},
        "perLabel": per_label,
    }
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "results.json": pretty_json(summary),
        "per-label.csv": _csv(per_label, list(per_label[0].keys()) if per_label else ["labelFileId"]),
        "per-section.csv": _csv([{"section": k, **v} for k, v in summary["perSection"].items()],
                                ["section", "covered", "proposed", "machineShare", "UNMATCHED_NO_ENTRY", "UNMATCHED_PARTIAL", "UNMATCHED_AMBIGUOUS", "UNMATCHED_GUARD_FAILED"]),
        "unmatched-statements.csv": _csv(unmatched, ["labelFileId", "statementId", "page", "section", "role", "status", "reason", "confidence", "ops", "detectedLanguage", "englishText"]),
        "ambiguous-candidates.csv": _csv(ambiguous, ["labelFileId", "statementId", "page", "section", "kind", "entryIds", "englishText"]),
        "rejected-candidates.csv": _csv(rejected, ["labelFileId", "statementId", "page", "section", "status", "rule", "reason", "guards", "englishText"]),
        "unreadable-pages.csv": _csv(unreadable, ["labelFileId", "page", "kind", "cidRatio", "chars"]),
        "proposed-matches.jsonl": "".join(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n" for r in proposed),
        "safety-report.json": pretty_json({"schemaVersion": "1.0.0", "summary": summary["safety"], "candidates": safety}),
    }
    for name, text in files.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    return summary


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in RULESETS:
        sys.stderr.write(f"usage: python benchmark/g1/implementation.py {{{'|'.join(RULESETS)}}} <output-dir>\n")
        return 2
    s = run(argv[0], Path(argv[1]))
    sys.stdout.write(json.dumps({"rules": s["segmentationRules"], "totals": s["totals"], "provenanceComplete": s["provenance"]["complete"],
                                 "safetyViolations": s["safety"]["violations"], "gate": s["gatePreliminary"]["decision"]}) + "\n")
    return 1 if s["processingFailures"] else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
