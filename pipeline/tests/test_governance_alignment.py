"""N1 governance alignment: the exact I8 notice, unchanged ADR-002 status names, AGENTS.md and the service-worker cache scope.

Requirements: SAFE-003 (I8), DEC-024 (reason chips), DEC-025 (status rename deferred), DEC-026 (shell-only precache), ADR-001, ADR-002.
These tests read files only.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import kiro_checks as kc  # noqa: E402

from ev_pipeline.translate.status import ALL_STATUSES  # noqa: E402

I18N = ROOT / "app" / "src" / "i18n"
REASONS = ("PENDING_HUMAN_REVIEW", "OCR_REQUIRED", "NOT_IN_SOURCE")
ADR002_STATUSES = (
    "VERIFIED_GUIDE_EXACT", "VERIFIED_GUIDE_TEMPLATE", "VERIFIED_OFFICIAL_LABEL", "HUMAN_REVIEWED",
    "PENDING_REVIEW", "AMBIGUOUS", "UNAVAILABLE", "REJECTED", "STALE_VERSION",
)


def _dictionary(lang: str) -> dict[str, str]:
    return json.loads((I18N / f"{lang}.json").read_text(encoding="utf-8"))


def test_the_exact_i8_notice_is_the_reader_notice_in_every_ui_language() -> None:
    for lang in ("es", "en"):
        assert _dictionary(lang)["reader.none"] == kc.UNMATCHED_NOTICE, lang


def test_reason_chips_exist_in_both_languages_and_never_alter_the_notice() -> None:
    for lang in ("es", "en"):
        d = _dictionary(lang)
        for reason in REASONS:
            text = d[f"reason.{reason}"]
            assert text.strip() and kc.UNMATCHED_NOTICE not in text, (lang, reason)


def test_adr002_status_names_are_unchanged_in_python_typescript_and_the_adr() -> None:
    assert ALL_STATUSES == ADR002_STATUSES
    ts = (ROOT / "app" / "src" / "lib" / "status.ts").read_text(encoding="utf-8")
    block = ts.split("export const ALL_STATUSES", 1)[1].split("];", 1)[0]
    assert set(re.findall(r"'([A-Z_]+)'", block)) == set(ADR002_STATUSES)
    adr = (ROOT / "docs" / "architecture" / "ADR-002-VERIFIED-SPANISH-SOURCES.md").read_text(encoding="utf-8")
    assert all(f"`{status}`" in adr for status in ADR002_STATUSES)
    assert "HUMAN_VERIFIED_LABEL_ASSOCIATION" not in ts and "HUMAN_VERIFIED_LABEL_ASSOCIATION" not in ALL_STATUSES
    assert not set(REASONS) & set(ALL_STATUSES)  # reason codes are display-only, never statuses


def test_agents_md_matches_current_steering_and_keeps_every_invariant() -> None:
    text = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert kc.UNMATCHED_NOTICE in text
    # current architecture: three pathways (ADR-002) and capability-specific gates (ADR-001)
    for needle in ("ADR-001", "ADR-002", "VERIFIED_OFFICIAL_LABEL", "VERIFIED_GUIDE_EXACT", "HUMAN_REVIEWED", "G1 is PASS", "NO_GO", "60%", *REASONS):
        assert needle in text, needle
    # stale pre-ADR rules are gone
    assert "Phase 1-6" not in text and "Not PASS means stop" not in text
    assert "Spanish shown must be byte-identical to a VERIFIED EPA Spanish Translation Guide entry or a verified template." not in text
    # invariants that must not be dropped or weakened
    for needle in ("LLM", "original English statement", "negation", "ambiguous", "silently pick", "EPA-approved", "compliant",
                   "validated by users", "works offline", "REI", "Humans only", "G1 PASS", "PENDING"):
        assert needle in text, needle


def test_service_worker_scope_is_shell_only_in_config_and_source() -> None:
    config = (ROOT / "app" / "vite.config.ts").read_text(encoding="utf-8")
    patterns = re.search(r"globPatterns:\s*\[([^\]]*)\]", config)
    assert patterns is not None and "json" not in patterns.group(1) and "pdf" not in patterns.group(1)
    assert "'data/**'" in config
    source = (ROOT / "app" / "src" / "service-worker.ts").read_text(encoding="utf-8")
    code = "\n".join(line for line in source.splitlines() if not line.strip().startswith("//"))
    assert "StaleWhileRevalidate" not in code and "CacheFirst" not in code and "cache.put" not in code
    assert code.count("registerRoute(") == 1 and "!url.pathname.includes('/data/')" in code
    scripts = json.loads((ROOT / "app" / "package.json").read_text(encoding="utf-8"))["scripts"]
    assert scripts["build"].endswith("node scripts/verify-precache.mjs")
