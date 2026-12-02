"""Three-label G1 feasibility pilot. This is NOT a G1 benchmark and never changes the corpus, the threshold or the gate.

What it does
  select   apply the documented selection rule (PPLS metadata + page counts + a seeded tie-break; no parser output)
  prepare  make sure the pilot labels have EMPTY annotation packages (reviewer A; reviewer B for the independent label)
  probe    segmentation-independent machine analysis: for every statement in a guide-covered section, is there a guide phrase,
           and if it does not match, is the cause segmentation or genuine lack of guide coverage?
  report   write reports/g1/pilot/*  (human-dependent numbers are computed from submitted human packages, else PENDING)

What it never does: write gold rows, verify guide entries, record reviewer decisions, or call itself a benchmark result.
"""

from __future__ import annotations

import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "pipeline"))
import agreement as AG  # noqa: E402
import annotation as AN  # noqa: E402
import gold as GD  # noqa: E402
import metrics as MT  # noqa: E402

from ev_pipeline.guide.review_csv import FIELDS as GUIDE_FIELDS  # noqa: E402
from ev_pipeline.match.normalize import key  # noqa: E402
from ev_pipeline.pdf.extract import extract_pages  # noqa: E402
from ev_pipeline.run import process_label  # noqa: E402
from ev_pipeline.segment.sections import COVERED  # noqa: E402
from ev_pipeline.util import pretty_json  # noqa: E402

SEED = 20261126
PILOT_FIXED = ("000100-01295-20250703", "089432-00001-20250821")  # Warrior II, Parazone 3SL (named by the assignment)
MAX_PAGES = 40
OUT = ROOT / "reports" / "g1" / "pilot"
CORE_SECTIONS = ("SIGNAL", "KOOROC", "FIRST_AID", "PRECAUTIONARY", "PPE")  # least exposed to the segmenter sweeping in non-safety text
THRESHOLD = 0.60
NEAR, RELATED = 0.70, 0.40
CATEGORIES = ("EXACT", "EXACT_UNUSABLE_PAIR", "STREAM_COVERED", "PARTIAL", "NEAR_VARIANT", "RELATED", "NO_COUNTERPART")
# Effort assumptions are the project's own proposals (docs/16 §4: ~1,000+ statements in 10-15 h), NOT measured rates.
STMT_PER_HOUR = (70, 100)
VERIFY_MIN_PER_ENTRY = (1.0, 2.0)

_TOK = re.compile(r"[a-z0-9]+(?:['\-./%][a-z0-9]+)*")
_CID = re.compile(r"\(cid:\d+\)")


# --------------------------------------------------------------------------- selection
def select_pilot(manifest_labels: list[dict[str, Any]], seed: int = SEED) -> dict[str, Any]:
    """Rule, fixed before it was applied: the third label must (1) have a registry signal word (EPA PPLS) different from both fixed
    labels so the pilot spans Danger/Warning/Caution, (2) have a registrant different from both, (3) have <= 40 PDF pages so human
    effort stays bounded. Ties are broken by a seeded shuffle of the sorted ids. Nothing the parser or matcher produced is used."""
    by = {l["labelFileId"]: l for l in manifest_labels}
    fixed = [by[i] for i in PILOT_FIXED]
    sig = {(f["registrySignalWord"] or "").upper() for f in fixed}
    reg = {f["registrant"] for f in fixed}
    table, passing = [], []
    for l in sorted(manifest_labels, key=lambda x: x["labelFileId"]):
        lid = l["labelFileId"]
        if lid in PILOT_FIXED:
            continue
        why = []
        if (l["registrySignalWord"] or "").upper() in sig:
            why.append(f"registry signal word {l['registrySignalWord']!r} already represented")
        if l["registrant"] in reg:
            why.append(f"registrant {l['registrant']!r} already represented")
        if l["pages"] > MAX_PAGES:
            why.append(f"{l['pages']} pages > {MAX_PAGES}")
        table.append({"labelFileId": lid, "registrySignalWord": l["registrySignalWord"], "registrant": l["registrant"], "pages": l["pages"], "excludedBecause": why})
        if not why:
            passing.append(lid)
    order = sorted(passing)
    random.Random(seed).shuffle(order)
    third = order[0]
    trio = [*PILOT_FIXED, third]
    independent = min(trio, key=lambda i: (by[i]["pages"], i))
    return {"seed": seed, "fixed": list(PILOT_FIXED), "third": third, "candidatesAfterFilters": sorted(passing), "tieBreakOrder": order,
            "table": table, "labels": trio, "independentLabel": independent, "pages": {i: by[i]["pages"] for i in trio},
            "independentRule": "the pilot label with the fewest PDF pages (lowest human effort); ties by id",
            "filters": {"signalWordsExcluded": sorted(sig), "registrantsExcluded": sorted(reg), "maxPages": MAX_PAGES}}


# --------------------------------------------------------------------------- tokens and categories
def toks(text: str) -> tuple[str, ...]:
    return tuple(_TOK.findall(key(_CID.sub(" ", text))))


class GuideTokens:
    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self.rows = []
        for e in entries:
            if not e.get("en"):
                continue
            t = toks(e["en"].lstrip("- "))
            if not t:
                continue
            usable = e["pairing"] == "POSITIONAL_OK" and bool(e.get("es")) and not e.get("isTemplate")
            self.rows.append({"id": e["entryId"], "tokens": t, "set": frozenset(t), "usable": usable, "en": e["en"].lstrip("- ")})
        self.exact: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
        for r in self.rows:
            self.exact[r["tokens"]].append(r)
        # entries allowed to cover text inside a longer stream: usable pairs only, at least 3 tokens (a 1-2 word entry would match anywhere)
        self.stream = sorted((r for r in self.rows if r["usable"] and len(r["tokens"]) >= 3), key=lambda r: (-len(r["tokens"]), r["id"]))


def stream_coverage(statements: list[tuple[str, ...]], g: GuideTokens) -> list[float]:
    """Segmentation-independent coverage. Concatenate the statements of ONE section instance into a token stream, mark every token
    that lies inside an exact occurrence of a usable guide phrase (longest first, no overlap), and return the covered fraction of
    each statement. Statement boundaries play no role in what is covered, so this measures the guide, not the segmenter."""
    stream: list[str] = []
    owner: list[int] = []
    for i, t in enumerate(statements):
        stream += list(t)
        owner += [i] * len(t)
    covered = [False] * len(stream)
    firsts: dict[str, list[int]] = defaultdict(list)
    for pos, tok in enumerate(stream):
        firsts[tok].append(pos)
    for r in g.stream:
        t, n = r["tokens"], len(r["tokens"])
        for pos in firsts.get(t[0], []):
            if tuple(stream[pos:pos + n]) == t and not any(covered[pos:pos + n]):
                for k in range(pos, pos + n):
                    covered[k] = True
    out = []
    for i, t in enumerate(statements):
        out.append((sum(1 for k, o in enumerate(owner) if o == i and covered[k]) / len(t)) if t else 0.0)
    return out


def categorize(stmt: str, g: GuideTokens, covered_fraction: float) -> dict[str, Any]:
    """One statement, one category. EXACT/EXACT_UNUSABLE_PAIR: the statement equals a guide phrase. STREAM_COVERED: not equal, but every
    token lies inside exact guide phrases (a better segmenter could match it). PARTIAL: only part is covered (the label says more
    than the guide does). The rest is graded by word overlap with the closest guide phrase, which is a diagnostic and never a match."""
    t = toks(stmt)
    base = {"entries": [], "usable": False, "tokens": len(t), "jaccard": 0.0, "coveredFraction": round(covered_fraction, 3)}
    if not t:
        return base | {"category": "NO_COUNTERPART"}
    if t in g.exact:
        es = g.exact[t]
        ok = any(r["usable"] for r in es)
        return base | {"category": "EXACT" if ok else "EXACT_UNUSABLE_PAIR", "entries": [r["id"] for r in es], "usable": ok, "jaccard": 1.0}
    if covered_fraction >= 1.0:
        return base | {"category": "STREAM_COVERED", "usable": True, "jaccard": 1.0}
    ts = frozenset(t)
    best, best_j = None, 0.0
    for r in g.rows:
        j = len(ts & r["set"]) / len(ts | r["set"])
        if j > best_j:
            best, best_j = r, j
    near = [best["id"]] if best and best_j >= RELATED else []
    if covered_fraction > 0:
        return base | {"category": "PARTIAL", "entries": near, "jaccard": round(best_j, 3)}
    cat = "NEAR_VARIANT" if best_j >= NEAR else "RELATED" if best_j >= RELATED else "NO_COUNTERPART"
    return base | {"category": cat, "entries": near, "jaccard": round(best_j, 3), "usable": bool(best and best["usable"])}


def share(num: int, den: int) -> float | None:
    return (num / den) if den else None


def summarize(rows: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(rows)
    c = Counter(r["category"] for r in rows)
    tok = Counter()
    for r in rows:
        tok[r["category"]] += r["tokens"]
    total_tok = sum(tok.values())
    covered_tok = sum(r["coveredFraction"] * r["tokens"] for r in rows)
    return {
        "statements": n, "tokens": total_tok, "byCategory": {k: c[k] for k in CATEGORIES},
        "tokenShareByCategory": {k: share(tok[k], total_tok) for k in CATEGORIES},
        "tokenShareInsideExactGuidePhrases": share(round(covered_tok), total_tok),
        "engineWouldMatchIfVerified": share(sum(1 for r in rows if r.get("engineHypothetical")), n),
        "exactButEngineRejects": sum(1 for r in rows if r["category"] == "EXACT" and not r.get("engineHypothetical")),
        "ceilings": {
            "A_exactOnly": share(c["EXACT"], n),
            "B_plusSegmentationFixable": share(c["EXACT"] + c["STREAM_COVERED"], n),
            "B2_plusFlaggedPairsIfHumansResolveThem": share(c["EXACT"] + c["STREAM_COVERED"] + c["EXACT_UNUSABLE_PAIR"], n),
            "C_plusNearVariants_NOT_ACHIEVABLE_WITHOUT_FUZZY": share(c["EXACT"] + c["STREAM_COVERED"] + c["EXACT_UNUSABLE_PAIR"] + c["NEAR_VARIANT"], n),
        },
    }


def probe_label(lid: str, pdf: Path, entries: list[dict[str, Any]], g: GuideTokens, corpus_version: str) -> dict[str, Any]:
    pages = extract_pages(pdf)
    res = process_label(pdf, lid, entries, corpus_version)
    hyp: dict[str, str] = {}
    for r in res["hypothetical"]["results"]:
        for sid in r["statementIds"]:
            hyp[sid] = r["status"]
    covered = [s for s in res["statements"] if s["section_id"] in COVERED]
    by_inst: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for s in covered:
        by_inst[s["section_instance"]].append(s)
    frac: dict[str, float] = {}
    for inst in by_inst.values():
        for s, f in zip(inst, stream_coverage([toks(x["raw_text"]) for x in inst], g)):
            frac[s["statement_id"]] = f
    rows = []
    for s in covered:
        c = categorize(s["raw_text"], g, frac[s["statement_id"]])
        rows.append({"statementId": s["statement_id"], "page": s["page"], "section": s["section_id"], "role": s["role"], "text": s["raw_text"],
                     "confidence": s["confidence"], "engineHypothetical": hyp.get(s["statement_id"], "").startswith("HYPOTHETICAL"), **c})
    words = sum(len(l.words) for p in pages for l in p.lines)
    merged = sum(1 for p in pages for l in p.lines for w in l.words if re.fullmatch(r"[A-Za-z]{18,}", w.text))
    by_sec = {sec: summarize([r for r in rows if r["section"] == sec]) for sec in sorted({r["section"] for r in rows})}
    return {
        "labelFileId": lid, "pages": len(pages), "pageClasses": dict(Counter(res["pageClasses"].values())),
        "extraction": {"wordsExtracted": words, "longMergedTokens": merged, "xToleranceByPage": dict(Counter(p.x_tolerance for p in pages))},
        "sectionInstances": dict(Counter(i["sectionId"] for i in res["sectionInstances"])),
        "overall": summarize(rows), "coreSections": summarize([r for r in rows if r["section"] in CORE_SECTIONS]), "bySection": by_sec, "rows": rows,
    }


def candidate_entries(probes: dict[str, dict[str, Any]], g: GuideTokens) -> dict[str, set[str]]:
    """Guide entries a human must verify for the pilot: every entry whose English equals a pilot statement or lies inside one's covered text."""
    out: dict[str, set[str]] = defaultdict(set)
    for lid, p in probes.items():
        for r in p["rows"]:
            if r["category"] in ("EXACT", "EXACT_UNUSABLE_PAIR"):
                for e in r["entries"]:
                    out[e].add(lid)
    for lid, p in probes.items():  # entries that cover STREAM_COVERED text: re-find them by occurrence in the statement
        by_inst: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in p["rows"]:
            by_inst[r["section"]].append(r)
        for rows in by_inst.values():
            stream = [t for r in rows for t in toks(r["text"])]
            line = " " + " ".join(stream) + " "
            for r in g.stream:
                if (" " + " ".join(r["tokens"]) + " ") in line:
                    out[r["id"]].add(lid)
    return out


# --------------------------------------------------------------------------- human-dependent metrics (pure)
def compute_human_metrics(gold: dict[str, list[dict[str, Any]]], page_text: dict[str, dict[int, str]], statements: dict[str, list[dict[str, Any]]],
                          strict: dict[str, list[dict[str, Any]]], hyp: dict[str, list[dict[str, Any]]], es_by_entry: dict[str, str],
                          usable_ids: set[str]) -> dict[str, Any]:
    """Measures A..I separately. Inputs are human gold plus machine outputs; the denominator is every gold eligible statement."""
    per_label: dict[str, Any] = {}
    sections: dict[str, Counter[str]] = defaultdict(Counter)
    tot: Counter[str] = Counter()
    for lid, rows in gold.items():
        pt = page_text[lid]
        mm = MT.label_metrics(rows, statements[lid], strict[lid], es_by_entry)
        conv = [dict(r, status=r["status"].replace("HYPOTHETICAL_", "MATCHED_"), esSha256=es_by_entry.get((r["entryRefs"] or [None])[0]))
                for r in hyp[lid] if r["status"].startswith("HYPOTHETICAL")]
        mh = MT.label_metrics(rows, statements[lid], conv, es_by_entry)
        aligned = MT._align(rows, statements[lid])
        c: Counter[str] = Counter()
        for g in rows:
            c["gold"] += 1
            k_text = key(g["text"])
            near = " ".join(key(pt.get(p, "")) for p in (g["page"], g["page"] + 1))
            if k_text in near:
                c["A_textPresentExact"] += 1
            if k_text.replace(" ", "") in near.replace(" ", ""):
                c["A_textPresentIgnoringSpaces"] += 1
            if aligned[g["goldId"]] is not None:
                c["B_segmented"] += 1
            if g.get("goldGuideEntryId"):
                c["C_guideEnglishExists"] += 1
                if g["goldGuideEntryId"] in usable_ids:
                    c["C_guideEnglishExistsAndPairUsable"] += 1
            if mm["perGold"][g["goldId"]]:
                c["D_matchedStrict"] += 1
            if mh["perGold"][g["goldId"]]:
                c["D_matchedIfPairingOkEntriesWereVerified"] += 1
            s = sections[g["section"]]
            s["gold"] += 1
            s["matchedStrict"] += 1 if mm["perGold"][g["goldId"]] else 0
            s["guideEnglishExists"] += 1 if g.get("goldGuideEntryId") else 0
        per_label[lid] = dict(c) | {"acceptedMatches": mm["accepted"], "acceptedCorrectVsGold": mm["acceptedCorrect"]}
        tot.update(c)
        tot["accepted"] += mm["accepted"]
        tot["acceptedCorrect"] += mm["acceptedCorrect"]
    n = tot["gold"]
    return {
        "goldEligibleStatements": n,
        "A_pdfExtractionRecall": {"textPresentExact": share(tot["A_textPresentExact"], n), "textPresentIgnoringSpaces": share(tot["A_textPresentIgnoringSpaces"], n)},
        "B_statementSegmentationRecall": share(tot["B_segmented"], n),
        "C_guidePhraseAvailability": {"englishExists": share(tot["C_guideEnglishExists"], n), "englishExistsAndPairingUsable": share(tot["C_guideEnglishExistsAndPairUsable"], n)},
        "D_exactMatchingCoverage": {"strictVerifiedOnly": share(tot["D_matchedStrict"], n), "hypotheticalIfPairingOkEntriesWereVerified": share(tot["D_matchedIfPairingOkEntriesWereVerified"], n)},
        "E_acceptedMatchPrecision": share(tot["acceptedCorrect"], tot["accepted"]),
        "acceptedMatches": tot["accepted"],
        "perLabel": per_label,
        "perSection": {k: dict(v) | {"coverageStrict": share(v["matchedStrict"], v["gold"])} for k, v in sorted(sections.items())},
    }


# --------------------------------------------------------------------------- io helpers
def load_inputs() -> dict[str, Any]:
    manifest = json.loads((AN.CORPUS / "manifest.json").read_text(encoding="utf-8"))
    entries = json.loads((AN.GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]
    source = json.loads((AN.GUIDE_DIR / "source.json").read_text(encoding="utf-8"))
    return {"manifest": manifest, "entries": entries, "source": source}


def prepare(sel: dict[str, Any]) -> list[str]:
    msgs = []
    frozen = {l["labelFileId"]: l for l in AN.frozen_labels()}
    for lid in sel["labels"]:
        msgs.append(f"reviewer-a {lid}: {AN.make_package('reviewer-a', frozen[lid])}")
    msgs.append(f"reviewer-b {sel['independentLabel']}: {AN.make_package('reviewer-b', frozen[sel['independentLabel']])}")
    AN.record_templates()
    return msgs


def human_status(sel: dict[str, Any], entries: list[dict[str, Any]]) -> dict[str, Any]:
    guide = AN.Guide(entries)
    frozen = {l["labelFileId"]: l for l in AN.frozen_labels()}
    reasons, pk = [], {}
    for lid in sel["labels"]:
        a = AN.load_package("reviewer-a", frozen[lid], guide)
        pk[lid] = {"A": a["status"], "rows": len(a["rows"]), "pagesWithStatus": sum(1 for p in a["pages"] if p["page_status"]), "pages": frozen[lid]["pages"]}
        if a["status"] != "SUBMITTED":
            reasons.append(f"reviewer A has not submitted {lid} (status {a['status']})")
    ind = sel["independentLabel"]
    b = AN.load_package("reviewer-b", frozen[ind], guide) if AN.package_dir("reviewer-b", ind).exists() else None
    pk[ind]["B"] = b["status"] if b else "MISSING"
    if not b or b["status"] != "SUBMITTED":
        reasons.append(f"independent reviewer B has not submitted {ind} (status {pk[ind]['B']})")
    ver = {e["entryId"]: e["verification"]["status"] for e in entries}
    return {"packages": pk, "reasons": reasons, "complete": not reasons, "verifiedEntries": sum(1 for v in ver.values() if v == "VERIFIED")}


def gold_for_pilot(sel: dict[str, Any], entries: list[dict[str, Any]]) -> tuple[dict[str, list[dict[str, Any]]], list[str], dict[str, Any] | None]:
    """Gold rows and problems for the pilot labels, built only from SUBMITTED human packages; agreement for the independent label."""
    guide = AN.Guide(entries)
    frozen = {l["labelFileId"]: l for l in AN.frozen_labels()}
    adj = GD.read_adjudication()
    gold, problems, agreement = {}, [], None
    for lid in sel["labels"]:
        a = AN.load_package("reviewer-a", frozen[lid], guide)
        if a["status"] != "SUBMITTED":
            continue
        b = AN.load_package("reviewer-b", frozen[lid], guide) if (lid == sel["independentLabel"] and AN.package_dir("reviewer-b", lid).exists()) else None
        b_rows = b["rows"] if b and b["status"] == "SUBMITTED" else None
        rows, probs = GD.build_label_gold(frozen[lid], a["rows"], b_rows, adj, guide)
        if probs:
            problems += probs
        else:
            gold[lid] = rows
        if b_rows is not None:
            c = AG.compare_label(a["rows"], b_rows)
            agreement = {"label": lid, **{k: v for k, v in c.items() if k not in ("eligibility", "section", "guideEntry", "hasEquivalent")},
                         **{m: {k: v for k, v in c[m].items() if k != "pairs"} for m in ("eligibility", "section", "guideEntry", "hasEquivalent")}}
    return gold, problems, agreement


# --------------------------------------------------------------------------- exports
GOLD_COLS = ["label_file_id", "label_reg_no", "label_version", "reviewer", "package_status", "pdf_page", "section", "eligibility", "english_text", "route",
             "guide_entry_id", "match_status", "reviewer_decision", "notes"]


def export_gold_csv(sel: dict[str, Any], entries: list[dict[str, Any]]) -> int:
    """Consolidate what humans typed. With no human rows this is a header only: that is the honest state."""
    guide = AN.Guide(entries)
    frozen = {l["labelFileId"]: l for l in AN.frozen_labels()}
    n = 0
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "PILOT-GOLD-ANNOTATIONS.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, GOLD_COLS)
        w.writeheader()
        for lid in sel["labels"]:
            for rev, who in (("reviewer-a", "A"), ("reviewer-b", "B")):
                if rev == "reviewer-b" and lid != sel["independentLabel"]:
                    continue
                if not AN.package_dir(rev, lid).exists():
                    continue
                st = AN.load_package(rev, frozen[lid], guide)
                for r in st["rows"]:
                    w.writerow({"label_file_id": lid, "label_reg_no": frozen[lid]["labelRegNo"], "label_version": frozen[lid]["acceptedDate"], "reviewer": who,
                                "package_status": st["status"], "pdf_page": r["pdf_page"], "section": r["section"], "eligibility": r["eligibility"],
                                "english_text": r["english_text"], "route": r["route"], "guide_entry_id": r["guide_entry_id"], "match_status": r["match_status"],
                                "reviewer_decision": r["reviewer_decision"], "notes": r["notes"]})
                    n += 1
    return n


def export_guide_sheet(cands: dict[str, set[str]], entries: list[dict[str, Any]], source: dict[str, Any]) -> int:
    """Pilot verification sheet: standard importable columns + where the entry was found. Reviewer columns stay blank."""
    from ev_pipeline.guide import review_csv as R

    by = {e["entryId"]: e for e in entries}
    OUT.mkdir(parents=True, exist_ok=True)
    cols = [*GUIDE_FIELDS, "found_in_pilot_labels"]
    with (OUT / "PILOT-GUIDE-VERIFICATION.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        for eid in sorted(cands):
            row = R._row(by[eid], source)
            row["found_in_pilot_labels"] = ";".join(sorted(cands[eid]))
            w.writerow(row)
    return len(cands)


# --------------------------------------------------------------------------- reports
def pct(x: float | None, nd: int = 1) -> str:
    return "n/a" if x is None else f"{100 * x:.{nd}f}%"


def run_probe(sel: dict[str, Any], inp: dict[str, Any]) -> dict[str, dict[str, Any]]:
    g = GuideTokens(inp["entries"])
    return {lid: probe_label(lid, AN.CORPUS / "pdfs" / f"{lid}.pdf", inp["entries"], g, inp["source"]["corpusVersion"]) for lid in sel["labels"]}


def pool(probes: dict[str, dict[str, Any]], core_only: bool = False) -> dict[str, Any]:
    rows = [r for p in probes.values() for r in p["rows"] if (not core_only or r["section"] in CORE_SECTIONS)]
    return summarize(rows)


def build_coverage(sel: dict[str, Any], inp: dict[str, Any], probes: dict[str, dict[str, Any]], hs: dict[str, Any], human: dict[str, Any] | None,
                   agreement: dict[str, Any] | None, gold_problems: list[str], cands: dict[str, set[str]]) -> dict[str, Any]:
    entries = inp["entries"]
    st = Counter(e["verification"]["status"] for e in entries)
    return {
        "kind": "g1-feasibility-pilot", "isG1Benchmark": False, "g1Unchanged": {"labels": 20, "minCoverage": THRESHOLD, "criticalNegationErrors": 0,
                                                                                  "falseAcceptedTranslations": 0, "invalidTemplateSubstitutions": 0},
        "selection": {k: sel[k] for k in ("labels", "fixed", "third", "independentLabel", "seed", "pages")},
        "machineMeasurements": {
            "provenance": "Computed by the pipeline from the frozen PDFs and the extracted guide English. No human gold is used. Denominators are the PARSER's statements "
                          "inside guide-covered sections, so parser misses are not counted and swept-in non-safety text may inflate the denominator. These are diagnostics, not gate values.",
            "pooledAllCoveredSections": pool(probes), "pooledCoreSections": pool(probes, True), "coreSectionsDefinition": list(CORE_SECTIONS),
            "perLabel": {lid: {k: p[k] for k in ("pages", "pageClasses", "extraction", "sectionInstances", "overall", "coreSections", "bySection")} for lid, p in probes.items()},
        },
        "humanDependent": {
            "status": "COMPUTED" if human else "PENDING", "reasons": hs["reasons"], "goldProblems": gold_problems, "packages": hs["packages"],
            "metrics": human, "independentReviewAgreement": agreement,
            "notComputed": [] if human else ["A pdfExtractionRecall", "B statementSegmentationRecall", "C guidePhraseAvailability (human)", "D exactMatchingCoverage",
                                             "E acceptedMatchPrecision", "F negationErrors", "G numberUnitErrors", "H templateErrors", "I perLabelPerSectionCoverage",
                                             "agreement"],
            "F_G_H_note": "Negation, number/unit and template errors can only be judged by a human audit of accepted matches. Templates are disabled, so no template substitution is attempted.",
        },
        "guideVerification": {"entriesTotal": len(entries), "verified": st["VERIFIED"], "rejected": st["REJECTED"], "needsManual": st["NEEDS_MANUAL"],
                              "pilotCandidateEntries": len(cands), "pilotCandidateEntriesWithUsablePairing": sum(1 for e in cands if next(x for x in entries if x["entryId"] == e)["pairing"] == "POSITIONAL_OK"),
                              "status": "PENDING: no entry is human-verified, so strict coverage on any label is 0 by construction"},
    }
