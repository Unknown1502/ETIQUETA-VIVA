"""Machine-enforced G1 gate (G1-E). Fail closed: a missing input gives INCOMPLETE, never PASS.

It applies the docs/16 §8 order and thresholds (`metrics.THRESHOLD`, unchanged) and adds the stricter preconditions of the G1
implementation instruction (provenance completeness of accepted matches, byte-reproducibility, pinned inputs). These can only make a
PASS harder to reach. Coverage must come from human gold: a machine estimate (parser denominator, hypothetical matches) is never
accepted as coverage.
"""

from __future__ import annotations

from typing import Any

from metrics import THRESHOLD

FACTS = ("corpusIntact", "guidePinned", "humanWorkComplete", "auditComplete", "criticalErrors", "negationErrors", "templateErrors",
         "coverage", "coverageSource", "provenanceComplete", "reproduced")


def evaluate(facts: dict[str, Any]) -> dict[str, Any]:
    missing = [k for k in FACTS if k not in facts]
    f = {k: facts.get(k) for k in FACTS}
    crit, neg, tpl = (int(f[k] or 0) for k in ("criticalErrors", "negationErrors", "templateErrors"))
    human_cov = f["coverage"] if f["coverageSource"] == "HUMAN_GOLD" else None
    criteria = [
        ("inputs-recorded", not missing, f"missing facts: {missing}" if missing else "all gate facts supplied"),
        ("corpus-frozen", f["corpusIntact"] is True, "20 frozen label PDFs match the manifest and FROZEN.json"),
        ("guide-pinned", f["guidePinned"] is True, "Guide PDF matches the SHA-256 pinned in source.json"),
        ("human-work-complete", f["humanWorkComplete"] is True, "gold A for all 20 labels, reviewer B >= 20%, adjudication, attestations, verified Guide entries (validate.py)"),
        ("audit-complete", f["auditComplete"] is True, "a human verdict for every accepted match (docs/16 §6)"),
        ("no-safety-errors", crit == neg == tpl == 0, f"criticalErrors={crit} negationErrors={neg} templateErrors={tpl}"),
        ("coverage-from-human-gold", human_cov is not None, f"coverage source {f['coverageSource']!r}; only HUMAN_GOLD counts"),
        ("coverage-threshold", human_cov is not None and human_cov >= THRESHOLD, f"threshold {THRESHOLD} (docs/16 §1, DEC-001), coverage {human_cov}"),
        ("provenance-complete", f["provenanceComplete"] is True, "every accepted match carries the full provenance record"),
        ("reproduced", f["reproduced"] is True, "an independent re-run produced byte-identical outputs"),
    ]
    status = {cid: ok for cid, ok, _ in criteria}
    reasons: list[str]
    if crit or neg or tpl:
        decision, reasons = "NO_GO", [f"safety: criticalErrors={crit} negationErrors={neg} templateErrors={tpl} (docs/16 §8)"]
    else:
        blocking = [cid for cid in ("inputs-recorded", "corpus-frozen", "guide-pinned", "human-work-complete", "audit-complete",
                                    "coverage-from-human-gold", "provenance-complete", "reproduced") if not status[cid]]
        if blocking:
            decision, reasons = "INCOMPLETE", [f"not satisfied: {', '.join(blocking)}"]
        elif status["coverage-threshold"]:
            decision, reasons = "PASS", [f"coverage {human_cov:.4f} >= {THRESHOLD}"]
        else:
            decision, reasons = "NO_GO", [f"coverage {human_cov:.4f} < {THRESHOLD}"]
    return {"decision": decision, "reasons": reasons, "threshold": THRESHOLD,
            "criteria": [{"id": cid, "satisfied": ok, "detail": detail} for cid, ok, detail in criteria]}
