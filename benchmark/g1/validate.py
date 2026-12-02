"""G1 annotation completeness validation (user requirement 5). `python benchmark/g1/validate.py` (also `ev gold validate`).

Exit 0 only when every check PASSES. PENDING = human work outstanding. FAIL = inconsistency, tampering, or a violated rule.
Coverage is NOT COMPUTABLE unless this returns complete (benchmark/g1/run.py enforces it).
Nothing here creates annotations, verifies guide entries, or fills adjudication decisions.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "pipeline"))
import agreement as AG  # noqa: E402
import annotation as AN  # noqa: E402
import freeze as FZ  # noqa: E402
import gold as GD  # noqa: E402
import select_b as SB  # noqa: E402

from ev_pipeline.util import pretty_json  # noqa: E402

REPORTS = HERE.parents[1] / "reports" / "g1"
MIN_DW = 10


def chk(cid: str, title: str, status: str, detail: str, items: list[str] | None = None) -> dict[str, Any]:
    return {"id": cid, "title": title, "status": status, "detail": detail, "items": (items or [])[:40]}


def load_guide() -> tuple[AN.Guide, list[dict[str, Any]]]:
    entries = json.loads((AN.GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]
    return AN.Guide(entries), entries


def b_selection() -> dict[str, Any] | None:
    p = SB.OUT
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def collect() -> dict[str, Any]:
    ctx: dict[str, Any] = {"checks": [], "labels": {}}
    probs = FZ.check(AN.CORPUS)
    ctx["corpusProblems"] = probs
    if probs:
        ctx["checks"].append(chk("corpus-frozen", "Corpus frozen and intact", "FAIL", f"{len(probs)} problem(s)", probs))
        return ctx
    ctx["checks"].append(chk("corpus-frozen", "Corpus frozen and intact", "PASS", "20 labels, hashes and sources verified"))
    labels = AN.frozen_labels()
    guide, entries = load_guide()
    ctx["guide"], ctx["entries"], ctx["labelMeta"] = guide, entries, {l["labelFileId"]: l for l in labels}
    sel = b_selection()
    ctx["selection"] = sel
    for l in labels:
        lid = l["labelFileId"]
        a = AN.load_package("reviewer-a", l, guide)
        b = AN.load_package("reviewer-b", l, guide) if AN.package_dir("reviewer-b", lid).exists() else None
        ctx["labels"][lid] = {"label": l, "a": a, "b": b}
    return ctx


def summarize_issues(issues: list[dict[str, Any]]) -> tuple[int, int]:
    return sum(1 for i in issues if i["level"] == "ERROR"), sum(1 for i in issues if i["level"] == "PENDING")


def b_ready(rec: dict[str, Any]) -> bool:
    return rec["b"] is not None and rec["b"]["status"] == "SUBMITTED"


def expected_gold(ctx: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Per label: gold rows if computable, else problems. Reads submitted A (and submitted B) only."""
    out: dict[str, dict[str, Any]] = {}
    adjud = GD.read_adjudication()
    for lid, rec in ctx["labels"].items():
        if rec["a"]["status"] != "SUBMITTED":
            out[lid] = {"rows": None, "problems": [f"{lid}: reviewer A has not submitted a valid package"]}
            continue
        b_rows = rec["b"]["rows"] if b_ready(rec) else None
        rows, probs = GD.build_label_gold(rec["label"], rec["a"]["rows"], b_rows, adjud, ctx["guide"])
        out[lid] = {"rows": rows if not probs else None, "problems": probs}
    return out


def compute_agreement(ctx: dict[str, Any], gold: dict[str, dict[str, Any]]) -> dict[str, Any]:
    sel = ctx["selection"]
    double = [lid for lid, r in ctx["labels"].items() if b_ready(r) and r["a"]["status"] == "SUBMITTED"]
    per = {lid: AG.compare_label(ctx["labels"][lid]["a"]["rows"], ctx["labels"][lid]["b"]["rows"]) for lid in double}
    a_total = sum(sum(1 for x in r["a"]["rows"] if x["eligibility"] == "ELIGIBLE") for r in ctx["labels"].values() if r["a"]["status"] == "SUBMITTED")
    a_double = sum(per[lid]["aEligible"] for lid in double)
    frac = (a_double / a_total) if a_total else None
    required = list(sel["selected"]) if sel else []
    missing_req = [i for i in required if i not in double]
    pending_adj = sum(1 for lid in double for it in GD.pending_items(lid, ctx["labels"][lid]["a"]["rows"], ctx["labels"][lid]["b"]["rows"])
                      if not _has_decision(it, GD.read_adjudication()))
    pooled = AG.pool(per) if per else None
    reasons = []
    if not double:
        reasons.append("no label has been independently annotated by reviewer B")
    if len(double) < SB.MIN_LABELS:
        reasons.append(f"{len(double)} label(s) double-annotated; at least {SB.MIN_LABELS} required")
    if missing_req:
        reasons.append(f"selected labels not yet submitted by reviewer B: {missing_req}")
    if frac is not None and frac < SB.MIN_FRACTION:
        nxt = [i for i in (sel or {}).get("extensionOrder", []) if i not in double][:1]
        reasons.append(f"double-annotated labels hold {frac:.1%} of reviewer A's eligible statements; at least {SB.MIN_FRACTION:.0%} required (next in extension order: {nxt})")
    if frac is None and double:
        reasons.append("reviewer A has no eligible statements to compare against")
    if pending_adj:
        reasons.append(f"{pending_adj} disagreement/ambiguity row(s) have no recorded adjudication")
    status = "NOT_COMPUTABLE" if not double else ("COMPLETE" if not reasons else "PENDING")
    doc: dict[str, Any] = {
        "schemaVersion": "1.0.0", "status": status, "reasonsIncomplete": reasons, "selectionSeed": SB.SEED,
        "labelsDoubleAnnotated": double, "requiredLabels": required, "fractionOfAEligibleDoubleAnnotated": frac,
        "adjudicationPending": pending_adj,
        "inputs": {lid: {"a_sha16": GD.sha16(ctx["labels"][lid]["a"]["rows"]), "b_sha16": GD.sha16(ctx["labels"][lid]["b"]["rows"])} for lid in double},
        "perLabel": {lid: {k: v for k, v in r.items() if k not in ("eligibility", "section", "guideEntry", "hasEquivalent")} | {
            m: {k: v for k, v in r[m].items() if k != "pairs"} for m in ("eligibility", "section", "guideEntry", "hasEquivalent")} for lid, r in per.items()},
        "pooled": pooled,
        "metricsNote": "Cohen's kappa over aligned statement pairs; null when undefined (no items or chance agreement = 1). Boundary agreement is the Jaccard/Dice overlap of the two reviewers' statement sets.",
    }
    if pooled:
        doc["percentAgreement"] = pooled["guideEntry"]["rawAgreement"]
        doc["percentAgreementBasis"] = "goldGuideEntryId, over statements both reviewers marked ELIGIBLE"
    return doc


def _has_decision(item: dict[str, str], adjud: list[dict[str, str]]) -> bool:
    return any(a["label_file_id"] == item["label_file_id"] and a["row_ref_a"] == item["row_ref_a"] and a["row_ref_b"] == item["row_ref_b"] and a["decision"] for a in adjud)


def run_checks(ctx: dict[str, Any]) -> dict[str, Any]:
    if ctx["corpusProblems"]:
        return ctx
    checks = ctx["checks"]
    L = ctx["labels"]
    # 2. reviewer A submitted
    na = [lid for lid, r in L.items() if r["a"]["status"] != "SUBMITTED"]
    st = Counter(r["a"]["status"] for r in L.values())
    changed = [lid for lid, r in L.items() if r["a"]["status"] == "SUBMITTED_THEN_CHANGED"]
    checks.append(chk("a-submitted", "Every corpus label annotated by reviewer A and submitted", "FAIL" if changed else "PASS" if not na else "PENDING",
                      f"{len(L) - len(na)} of {len(L)} submitted ({dict(st)})", [f"{x}: {L[x]['a']['status']}" for x in na]))
    # 3. pages
    unrev = {lid: sum(1 for p in r["a"]["pages"] if not p["page_status"]) if r["a"]["pages"] else r["label"]["pages"] for lid, r in L.items()}
    tot_pages = sum(r["label"]["pages"] for r in L.values())
    unrev_n = sum(unrev.values())
    page_err = [f"{lid}: {i['message']}" for lid, r in L.items() for i in r["a"]["issues"] if i["code"] in ("PAGE_NO_ROWS", "PAGE_HAS_ROWS", "PAGE_STATUS", "PAGE_ROW", "PAGE_DUP", "PAGE_MISSING")]
    checks.append(chk("page-status", "Every source page has an annotation status consistent with its rows", "FAIL" if page_err else "PASS" if unrev_n == 0 else "PENDING",
                      f"{tot_pages - unrev_n} of {tot_pages} pages have a status", page_err or [f"{k}: {v} page(s) unreviewed" for k, v in unrev.items() if v]))
    # 4. row validity
    rowerr = [f"{lid}: row {i['row']} {i['code']}: {i['message']}" for lid, r in L.items() for i in r["a"]["issues"] if i["level"] == "ERROR" and i["code"] not in ("PAGE_NO_ROWS", "PAGE_HAS_ROWS", "PAGE_STATUS", "PAGE_ROW", "PAGE_DUP", "PAGE_MISSING")]
    rowerr += [f"{lid} (reviewer B): row {i['row']} {i['code']}: {i['message']}" for lid, r in L.items() if r["b"] for i in r["b"]["issues"] if i["level"] == "ERROR"]
    n_rows = sum(len(r["a"]["rows"]) for r in L.values())
    # A check that examined nothing is PENDING, never PASS: zero errors over zero rows is not evidence.
    checks.append(chk("rows-valid", "Every statement row is well-formed and its guide claims match the guide",
                      "FAIL" if rowerr else "PASS" if (n_rows > 0 and not na) else "PENDING",
                      f"{n_rows} row(s) by reviewer A across {len(L) - len(na)} submitted label(s); {len(rowerr)} error(s)" + ("; nothing to evaluate yet" if n_rows == 0 else ""), rowerr))
    # 5. signal words
    sig = {lid: r["a"].get("label_review") for lid, r in L.items()}
    rec = {lid: s["signal_word_on_label"] for lid, s in sig.items() if s and s["signal_word_on_label"]}
    dw = sum(1 for v in rec.values() if v in ("DANGER", "WARNING"))
    if len(rec) < len(L):
        s_status, s_detail = "PENDING", f"{len(rec)} of {len(L)} labels have a human-recorded signal word; {dw} are DANGER/WARNING so far"
    else:
        s_status = "PASS" if dw >= MIN_DW else "FAIL"
        s_detail = f"{dw} of {len(L)} labels carry DANGER or WARNING (need {MIN_DW})"
    checks.append(chk("signal-words", "Human-recorded signal words give at least 10 DANGER/WARNING labels", s_status, s_detail))
    # 6/7. adjudication and gold
    gold = expected_gold(ctx)
    ctx["goldExpected"] = gold
    adjud = []
    adj_err: list[str] = []
    try:
        adjud = GD.read_adjudication()
    except ValueError as exc:
        adj_err.append(str(exc))
    for r in adjud:
        for m in GD.validate_adjudication_row(r):
            adj_err.append(f"{r['label_file_id']} A{r['row_ref_a'] or '-'} B{r['row_ref_b'] or '-'}: {m}")
    stale = []
    for r in adjud:
        rec_ = L.get(r["label_file_id"])
        if rec_ and rec_["a"]["rows"] and r["a_rows_sha16"] and r["a_rows_sha16"] != GD.sha16(rec_["a"]["rows"]):
            stale.append(f"{r['label_file_id']}: adjudication was recorded against different reviewer-A rows")
        if rec_ and rec_["b"] and rec_["b"]["rows"] and r["b_rows_sha16"] and r["b_rows_sha16"] != GD.sha16(rec_["b"]["rows"]):
            stale.append(f"{r['label_file_id']}: adjudication was recorded against different reviewer-B rows")
    unresolved = [p for g in gold.values() for p in g["problems"] if "unresolved" in p or "AMBIGUOUS" in p]
    other_gold_problems = [p for g in gold.values() for p in g["problems"] if p not in unresolved and "has not submitted" not in p]
    if adj_err or stale or other_gold_problems:
        a_status = "FAIL"
    elif na or unresolved:
        a_status = "PENDING"  # cannot be judged resolved while reviewer A has not submitted every label
    else:
        a_status = "PASS"
    checks.append(chk("adjudication", "Disagreements and ambiguous cases are resolved by recorded human adjudication", a_status,
                      f"{len(unresolved)} unresolved item(s); {len(adjud)} adjudication row(s) on file" + ("; not evaluable until every label is submitted" if na else ""),
                      adj_err + stale + other_gold_problems + unresolved))
    # 8. gold files
    gold_state, gold_items = [], []
    for lid, g in gold.items():
        p = AN.GOLD / f"{lid}.jsonl"
        if g["rows"] is None:
            gold_state.append("PENDING")
            gold_items.append(f"{lid}: not computable yet")
        elif not p.exists():
            gold_state.append("PENDING")
            gold_items.append(f"{lid}: run `annotate.py import` to write gold")
        else:
            cur = p.read_text(encoding="utf-8")
            exp = "".join(json.dumps(x, sort_keys=True, ensure_ascii=False) + "\n" for x in g["rows"])
            gold_state.append("PASS" if cur == exp else "FAIL")
            if cur != exp:
                gold_items.append(f"{lid}: gold file differs from what the submitted CSVs produce (edited by hand, or stale)")
    checks.append(chk("gold-files", "Every label has a gold file that equals the submitted annotation", "FAIL" if "FAIL" in gold_state else "PASS" if all(s == "PASS" for s in gold_state) else "PENDING",
                      f"{gold_state.count('PASS')} of 20 gold files present and consistent", gold_items))
    # 9. guide verification of referenced entries
    refs: dict[str, list[str]] = {}
    for lid, g in gold.items():
        rows = g["rows"] if g["rows"] is not None else [{"goldGuideEntryId": x["guide_entry_id"]} for x in L[lid]["a"]["rows"] if x["eligibility"] == "ELIGIBLE" and x["guide_entry_id"]]
        for x in rows:
            if x.get("goldGuideEntryId"):
                refs.setdefault(x["goldGuideEntryId"], []).append(lid)
    by_id = {e["entryId"]: e for e in ctx["entries"]}
    not_ver = {i: by_id[i]["verification"]["status"] for i in refs if by_id[i]["verification"]["status"] != "VERIFIED"}
    rej = [i for i, s in not_ver.items() if s == "REJECTED"]
    gold_all_ready = all(g["rows"] is not None for g in gold.values())
    g_status = "FAIL" if rej else "PASS" if (not not_ver and gold_all_ready) else "PENDING"
    checks.append(chk("guide-verified", "Every guide entry that gold relies on is human-verified", g_status,
                      (f"{len(refs) - len(not_ver)} of {len(refs)} referenced entries verified" if refs else "no guide entries are referenced yet")
                      + ("" if gold_all_ready else "; gold is not complete for every label, so this cannot be judged final"),
                      [f"{i}: {s}" + (" (gold relies on a rejected entry; adjudicate)" if s == "REJECTED" else "") for i, s in sorted(not_ver.items())]))
    # 10. reviewer B and agreement
    ag = compute_agreement(ctx, gold)
    ctx["agreement"] = ag
    ag_p = AN.GOLD / "agreement.json"
    on_disk = json.loads(ag_p.read_text(encoding="utf-8")) if ag_p.exists() else None
    fresh = on_disk is not None and on_disk.get("inputs") == ag["inputs"] and on_disk.get("status") == ag["status"]
    if ag["status"] == "COMPLETE" and not fresh:
        st_b, d_b = "PENDING", "reviewer-B review is complete but gold/agreement.json is missing or stale: run `annotate.py agreement`"
    elif ag["status"] == "COMPLETE":
        st_b, d_b = "PASS", f"{len(ag['labelsDoubleAnnotated'])} labels double-annotated; {ag['fractionOfAEligibleDoubleAnnotated']:.1%} of reviewer A's eligible statements"
    else:
        st_b, d_b = "PENDING", f"agreement {ag['status']}"
    checks.append(chk("reviewer-b", "Independent reviewer B covers >= 4 labels and >= 20% of statements, with agreement computed", st_b, d_b, ag["reasonsIncomplete"]))
    # 11. attestation / independence record
    unattested = [f"{lid} ({who})" for lid, r in L.items() for who, p in (("A", r["a"]), ("B", r["b"])) if p and p["submission"] and not p["submission"].get("attestation", {}).get("attested")]
    n_sub = sum(1 for r in L.values() for p in (r["a"], r["b"]) if p and p["submission"])
    checks.append(chk("attestations", "Every submission carries the reviewer's independence attestation",
                      "FAIL" if unattested else "PASS" if n_sub else "PENDING", f"{n_sub} submission(s) on file; {len(unattested)} without attestation", unattested))
    return ctx


def overall(ctx: dict[str, Any]) -> tuple[bool, list[str]]:
    bad = [c for c in ctx["checks"] if c["status"] != "PASS"]
    return not bad, [f"{c['id']}: {c['status']} ({c['detail']})" for c in bad]


# --------------------------------------------------------------------------- reports
def gold_status_md(ctx: dict[str, Any]) -> str:
    complete, reasons = overall(ctx)
    L = [
        "# Gold annotation status", "",
        f"**Overall: {'COMPLETE' if complete else 'INCOMPLETE'}.** Coverage is {'computable' if complete else '**NOT COMPUTABLE**'}.", "",
        "This report is generated by `python benchmark/g1/validate.py`. It reports what people have recorded. It never fills anything in.", "",
        "## Checks", "", "| Check | Status | Detail |", "|---|---|---|",
        *[f"| {c['title']} | **{c['status']}** | {c['detail']} |" for c in ctx["checks"]], "",
    ]
    for c in ctx["checks"]:
        if c["status"] != "PASS" and c["items"]:
            L += [f"### {c['id']}", "", *[f"- {i}" for i in c["items"]], ""]
    if "labels" in ctx and ctx["labels"] and not ctx["corpusProblems"]:
        sel = (ctx["selection"] or {}).get("selected", [])
        L += ["## Per label", "", "| Label | Pages | Reviewer A | Pages with status | A rows | A issues (err/pending) | Reviewer B |", "|---|---|---|---|---|---|---|"]
        for lid, r in ctx["labels"].items():
            a, b = r["a"], r["b"]
            pg = sum(1 for p in a["pages"] if p["page_status"])
            e, p = summarize_issues(a["issues"])
            bs = (b["status"] if b else ("REQUIRED, not started" if lid in sel else "not required"))
            L.append(f"| `{lid}` | {r['label']['pages']} | {a['status']} | {pg}/{r['label']['pages']} | {len(a['rows'])} | {e}/{p} | {bs} |")
        ag = ctx.get("agreement")
        if ag:
            L += ["", "## Reviewer B and agreement", "", f"Status: **{ag['status']}**. Seed {ag['selectionSeed']}. Selected labels: {', '.join(f'`{x}`' for x in ag['requiredLabels'])}.", ""]
            L += [f"- {x}" for x in ag["reasonsIncomplete"]] or ["- (none)"]
            if ag.get("pooled"):
                pl = ag["pooled"]
                L += ["", "| Measure | n | Raw agreement | Cohen's kappa |", "|---|---|---|---|"]
                for k, name in (("eligibility", "Eligibility"), ("section", "Section classification"), ("guideEntry", "Guide entry id"), ("hasEquivalent", "Has guide equivalent")):
                    m = pl[k]
                    L.append(f"| {name} | {m['n']} | {_f(m['rawAgreement'])} | {_f(m['cohenKappa'])} |")
                b_ = pl["boundary"]
                L.append(f"| Statement boundary (Jaccard / Dice) | {b_['population']} | {_f(b_['jaccard'])} / {_f(b_['dice'])} | n/a |")
    L += ["", "## Human work this report is waiting for", "",
          "1. Reviewer A annotates all 20 labels from the original PDFs (`benchmark/g1/annotation/reviewer-a/`).",
          "2. Reviewer B independently annotates the selected labels (`benchmark/g1/review/reviewer-b-selection.json`).",
          "3. An adjudicator resolves each row of `gold/adjudication.csv`.",
          "4. Reviewers verify the guide entries gold relies on (`data/guide/STGPL-2e-2024-12/verification/`).", ""]
    return "\n".join(L) + "\n"


def _f(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def guide_status_md(ctx: dict[str, Any]) -> str:
    entries = ctx.get("entries") or json.loads((AN.GUIDE_DIR / "entries.json").read_text(encoding="utf-8"))["entries"]
    st = Counter(e["verification"]["status"] for e in entries)
    flagged = [e for e in entries if e["pairing"] != "POSITIONAL_OK"]
    clean = [e for e in entries if e["pairing"] == "POSITIONAL_OK"]
    def cnt(es: list[dict[str, Any]]) -> Counter[str]:
        return Counter(e["verification"]["status"] for e in es)
    cc, cf = cnt(clean), cnt(flagged)
    recs = json.loads((AN.GUIDE_DIR / "verification.json").read_text(encoding="utf-8")).get("records", []) if (AN.GUIDE_DIR / "verification.json").exists() else []
    inval = [e["entryId"] for e in entries if e["verification"].get("invalidatedReason")]
    override = [e["entryId"] for e in entries if e["verification"].get("pairingOverride")]
    sec: dict[str, Counter[str]] = {}
    for e in entries:
        sec.setdefault(e["section"].split(".")[0] + "." + (e["section"].split(".") + [""])[1], Counter())[e["verification"]["status"]] += 1
    usable = sum(1 for e in entries if e["verification"]["status"] == "VERIFIED" and e["en"] and e["es"] and not e["isTemplate"])
    L = [
        "# Guide verification status", "",
        f"Guide: STGPL 2nd edition (Dec 2024), source SHA-256 `{json.loads((AN.GUIDE_DIR / 'source.json').read_text(encoding='utf-8'))['sha256'][:16]}…`.",
        "Only entries a person has marked VERIFIED can be accepted by the matching engine. Nothing is verified automatically.", "",
        "| | Entries | VERIFIED | REJECTED | NEEDS_MANUAL |", "|---|---|---|---|---|",
        f"| All | {len(entries)} | {st['VERIFIED']} | {st['REJECTED']} | {st['NEEDS_MANUAL']} |",
        f"| Cleanly paired (`guide-verification-clean.csv`) | {len(clean)} | {cc['VERIFIED']} | {cc['REJECTED']} | {cc['NEEDS_MANUAL']} |",
        f"| Flagged (`guide-verification-flagged.csv`) | {len(flagged)} | {cf['VERIFIED']} | {cf['REJECTED']} | {cf['NEEDS_MANUAL']} |", "",
        f"- Entries the strict matcher can use now (VERIFIED, both sides present, not a template): **{usable}**",
        f"- Decision records on file: {len(recs)}. Flagged entries verified with an explicit pairing override: {len(override)}.",
        f"- Decisions invalidated because the extracted text changed: {len(inval)}.",
        f"- Template candidates (never matched; need a DEC-008 rule): {sum(1 for e in entries if e['isTemplate'])}.", "",
        "## By guide section", "", "| Section | Entries | VERIFIED | REJECTED | NEEDS_MANUAL |", "|---|---|---|---|---|",
        *[f"| {k} | {sum(v.values())} | {v['VERIFIED']} | {v['REJECTED']} | {v['NEEDS_MANUAL']} |" for k, v in sorted(sec.items(), key=lambda kv: [int(x) if x.isdigit() else 0 for x in kv[0].split('.')])], "",
    ]
    gv = next((c for c in ctx["checks"] if c["id"] == "guide-verified"), None)
    if gv:
        L += ["## Entries gold relies on", "", f"Status: **{gv['status']}**. {gv['detail']}", "", *[f"- {i}" for i in gv["items"]], ""]
    L += ["## What is outstanding", "",
          f"- {st['NEEDS_MANUAL']} entries have no human decision.",
          "- Flagged entries stay unusable until a reviewer confirms the pairing against the PDF or rejects them.",
          "- Reviewers: ES-reviewer and/or SAF-reviewer, using the CSV sheets in `data/guide/STGPL-2e-2024-12/verification/`.", ""]
    return "\n".join(L) + "\n"


def write_reports(ctx: dict[str, Any]) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / "GOLD-ANNOTATION-STATUS.md").write_text(gold_status_md(ctx), encoding="utf-8")
    if "entries" in ctx:
        (REPORTS / "GUIDE-VERIFICATION-STATUS.md").write_text(guide_status_md(ctx), encoding="utf-8")


def validate(write: bool = True) -> dict[str, Any]:
    ctx = run_checks(collect())
    complete, reasons = overall(ctx)
    ctx["complete"], ctx["reasons"] = complete, reasons
    if write:
        write_reports(ctx)
    return ctx


def main(argv: list[str]) -> int:
    ctx = validate(write="--no-write" not in argv)
    for c in ctx["checks"]:
        sys.stdout.write(f"[{c['status']:7}] {c['id']}: {c['detail']}\n")
        for i in (c["items"][:5] if c["status"] != "PASS" else []):
            sys.stdout.write(f"          - {i}\n")
    sys.stdout.write("ANNOTATION COMPLETE\n" if ctx["complete"] else "ANNOTATION INCOMPLETE: coverage is NOT COMPUTABLE\n")
    return 0 if ctx["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
