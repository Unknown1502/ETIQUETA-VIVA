"""Validation checks behind the Kiro hooks. Each check returns (ok, messages).

Design rules:
- A check never reports success for something it did not examine. If there is nothing to examine it
  says so explicitly ("NOTHING_TO_CHECK") and the dispatcher logs that as `skipped`, not `pass`.
- Checks read files only. They never write, never call the network, never generate Spanish.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
import tokenize
from collections.abc import Iterable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GUIDE_DIR = ROOT / "data" / "guide" / "STGPL-2e-2024-12"
G1_RESULTS = ROOT / "benchmark" / "g1" / "results" / "g1-results.json"
G1_BASELINE = ROOT / "benchmark" / "g1" / "results" / "baseline.json"
G1_GOLD_DIR = ROOT / "benchmark" / "g1" / "gold"
G1_AUDIT = ROOT / "benchmark" / "g1" / "audit" / "audit.jsonl"

NOTHING = "NOTHING_TO_CHECK"
Result = tuple[bool, list[str]]

UNMATCHED_NOTICE = "Sin traducción oficial disponible en esta guía."
VERIFICATION_STATUSES = {"VERIFIED", "REJECTED", "NEEDS_MANUAL"}
ENTRY_ID_RE = re.compile(r"^STGPL2-\d+(\.\d+)*-\d{3,}$")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DECISIONS = {"PASS", "NO_GO", "INCOMPLETE"}


# --------------------------------------------------------------------------- helpers
def _run(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    try:
        proc = subprocess.run(  # noqa: S603 - fixed argv, no shell
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace"
        )
    except subprocess.TimeoutExpired:
        return 124, f"timeout after {timeout}s: {' '.join(cmd)}"
    except FileNotFoundError as exc:
        return 127, f"command not found: {exc}"
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def _tail(text: str, n: int = 40) -> list[str]:
    return text.splitlines()[-n:]


def _rel(p: Path) -> str:
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def collapse_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def entry_side_sha(text: str) -> str:
    """docs/10 §2.3: quotes removed, internal whitespace collapsed, no other change."""
    stripped = text.replace("\u201c", "").replace("\u201d", "").replace('"', "")
    return hashlib.sha256(collapse_ws(stripped).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- tests
def tests_engine() -> Result:
    tests = ROOT / "pipeline" / "tests"
    if not tests.exists() or not any(tests.rglob("test_*.py")):
        return True, [f"{NOTHING}: pipeline/tests has no test files yet"]
    code, out = _run([sys.executable, "-m", "pytest", "pipeline/tests", "-q", "-x", "--no-header"], ROOT, 280)
    return code == 0, [f"pytest exit={code}", *_tail(out)]


def tests_on_save(saved: str | None) -> Result:
    """Lightweight PostFileSave check: collect (import) tests without executing any test body.

    A saved test module is collected on its own; any other matched save collects the whole suite.
    Collection catches syntax and import errors, never runs tests and so never writes test artifacts.
    The full suite stays in `task-complete` (PostTaskExec) and in milestone verification.
    """
    tests = ROOT / "pipeline" / "tests"
    if not tests.exists() or not any(tests.rglob("test_*.py")):
        return True, [f"{NOTHING}: pipeline/tests has no test files yet"]
    target = "pipeline/tests"
    if saved:
        p = Path(saved)
        p = p if p.is_absolute() else ROOT / p
        try:
            rel = p.resolve().relative_to(tests.resolve())
        except ValueError:
            rel = None
        if rel is not None and p.name.startswith("test_") and p.suffix == ".py":
            target = (Path("pipeline") / "tests" / rel).as_posix()
    code, out = _run([sys.executable, "-m", "pytest", target, "--collect-only", "-q", "--no-header"], ROOT, 120)
    return code == 0, [f"pytest --collect-only {target} exit={code}", *_tail(out, 10)]


def negation_tests() -> Result:
    """Run only negation-related tests. No tests found is a FAILURE: engine code changed with no negation coverage."""
    tests = ROOT / "pipeline" / "tests"
    if not tests.exists():
        return False, ["NEGATION_TESTS_MISSING: pipeline/tests does not exist"]
    # Selection is by explicit marker, not by name: a -k name match can be satisfied by unrelated tests
    # (a parameter id such as "negation-safety-on-save" did exactly that). Negation tests must carry
    # @pytest.mark.negation (registered in pipeline/pyproject.toml).
    code, out = _run(
        [sys.executable, "-m", "pytest", "pipeline/tests", "-q", "--no-header", "-m", "negation"],
        ROOT,
        280,
    )
    if code == 5:
        return False, ["NEGATION_TESTS_MISSING: no tests marked @pytest.mark.negation exist", *_tail(out, 10)]
    return code == 0, [f"pytest(negation) exit={code}", *_tail(out)]


# --------------------------------------------------------------------------- guide provenance
def guide_provenance() -> Result:
    entries_path = GUIDE_DIR / "entries.json"
    if not entries_path.exists():
        return True, [f"{NOTHING}: {_rel(entries_path)} does not exist yet"]
    problems: list[str] = []
    try:
        raw = json.loads(entries_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, [f"entries.json is not valid JSON: {exc}"]
    entries: list[dict[str, Any]] = raw["entries"] if isinstance(raw, dict) and "entries" in raw else raw
    if not isinstance(entries, list):
        return False, ["entries.json must be a list or {entries:[...]}"]
    seen: set[str] = set()
    verified = 0
    for e in entries:
        eid = str(e.get("entryId", "<missing>"))
        if not ENTRY_ID_RE.match(eid):
            problems.append(f"{eid}: malformed entryId")
        if eid in seen:
            problems.append(f"{eid}: duplicate entryId")
        seen.add(eid)
        for f in ("section", "page", "en", "es", "enSha256", "esSha256", "verification"):
            if f not in e:
                problems.append(f"{eid}: missing field {f}")
        if "en" in e and "enSha256" in e and e["enSha256"] != entry_side_sha(str(e["en"])):
            problems.append(f"{eid}: enSha256 does not match the English text")
        if "es" in e and "esSha256" in e and e["esSha256"] != entry_side_sha(str(e["es"])):
            problems.append(f"{eid}: esSha256 does not match the Spanish text (Spanish was altered or hash is stale)")
        v = e.get("verification") or {}
        status = v.get("status")
        if status not in VERIFICATION_STATUSES:
            problems.append(f"{eid}: verification.status {status!r} not in {sorted(VERIFICATION_STATUSES)}")
        if status == "VERIFIED":
            verified += 1
            if not v.get("verifiedBy") or not v.get("verifiedAt"):
                problems.append(f"{eid}: VERIFIED without verifiedBy/verifiedAt (verification must be a recorded human act)")
    tpl_path = GUIDE_DIR / "templates.json"
    if tpl_path.exists():
        try:
            tpls = json.loads(tpl_path.read_text(encoding="utf-8"))
            items = tpls["templates"] if isinstance(tpls, dict) and "templates" in tpls else tpls
            for t in items:
                tid = str(t.get("templateId", t.get("entryId", "<missing>")))
                if not isinstance(t.get("templateVerified"), bool):
                    problems.append(f"template {tid}: templateVerified must be a boolean")
                if t.get("templateVerified") is True and not (t.get("approvedBy") and t.get("approvedAt")):
                    problems.append(f"template {tid}: templateVerified=true without approvedBy/approvedAt")
        except (json.JSONDecodeError, AttributeError, TypeError) as exc:
            problems.append(f"templates.json unreadable: {exc}")
    src = GUIDE_DIR / "source.json"
    pdf = next(iter(sorted(GUIDE_DIR.glob("*.pdf"))), None)
    if src.exists() and pdf is not None:
        try:
            pinned = json.loads(src.read_text(encoding="utf-8")).get("sha256")
            actual = hashlib.sha256(pdf.read_bytes()).hexdigest()
            if pinned and pinned != actual:
                problems.append(f"source.json sha256 does not match {pdf.name}")
        except json.JSONDecodeError:
            problems.append("source.json is not valid JSON")
    msgs = [f"entries={len(entries)} verified={verified}", *problems]
    return not problems, msgs


# --------------------------------------------------------------------------- Spanish literal guard
_ES_ACCENT = re.compile(r"[áéíóúñüÁÉÍÓÚÑÜ¿¡]")
# Distinctly Spanish function/content words. English homographs ("no", "use", "a", "me", "so") are
# deliberately excluded so English prose is not flagged.
_ES_WORDS = {
    "el", "la", "los", "las", "del", "que", "para", "por", "con", "una", "se", "su", "al", "lo",
    "como", "más", "muy", "este", "esta", "sobre", "cuando", "debe", "entre", "sin", "hasta",
    "llame", "evite", "lave", "utilice", "contacto", "piel", "ojos", "agua", "médico", "producto",
}
ALLOW_PRAGMA = "ev-allow-spanish:"
SCAN_DIRS = ("pipeline/ev_pipeline", "pipeline/tests", "benchmark", "mcp", "app/src", "scripts")
SKIP_PARTS = {"node_modules", "__pycache__", ".venv", "i18n", "fixtures"}


def _looks_spanish(s: str) -> bool:
    if s.strip() == UNMATCHED_NOTICE:
        return False
    if _ES_ACCENT.search(s):
        return True
    words = re.findall(r"[a-zA-ZáéíóúñÁÉÍÓÚÑ]+", s.lower())
    return len(words) >= 4 and len(set(words) & _ES_WORDS) >= 3


def _py_literals(text: str) -> Iterable[tuple[int, str]]:
    try:
        for tok in tokenize.generate_tokens(io.StringIO(text).readline):
            if tok.type == tokenize.STRING:
                yield tok.start[0], tok.string
    except (tokenize.TokenError, IndentationError):
        return


_TS_STR = re.compile(r"""(?P<q>["'`])(?P<body>(?:\\.|(?!(?P=q)).)*)(?P=q)""")


def _ts_literals(text: str) -> Iterable[tuple[int, str]]:
    for i, line in enumerate(text.splitlines(), 1):
        for m in _TS_STR.finditer(line):
            yield i, m.group("body")


def spanish_literal_guard(paths: list[Path] | None = None) -> Result:
    files: list[Path] = []
    if paths:
        files = [p for p in paths if p.suffix in {".py", ".ts", ".tsx"}]
    else:
        for d in SCAN_DIRS:
            base = ROOT / d
            if base.exists():
                files += [p for p in base.rglob("*") if p.suffix in {".py", ".ts", ".tsx"}]
    files = [p for p in sorted(set(files)) if not (SKIP_PARTS & set(p.parts))]
    if not files:
        return True, [f"{NOTHING}: no source files in scope"]
    hits: list[str] = []
    for p in files:
        if p.name in {"kiro_checks.py"}:  # this module contains the detection lexicon itself
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        literals = _py_literals(text) if p.suffix == ".py" else _ts_literals(text)
        for lineno, lit in literals:
            if lineno - 1 < len(lines) and ALLOW_PRAGMA in lines[lineno - 1]:
                continue
            if lineno - 2 >= 0 and ALLOW_PRAGMA in lines[lineno - 2]:
                continue
            body = lit.strip("\"'`rbfuRBFU")
            if _looks_spanish(body):
                hits.append(f"{_rel(p)}:{lineno}: Spanish-looking literal {body[:60]!r} (load from verified corpus or add '# {ALLOW_PRAGMA} <reason>')")
    return not hits, [f"scanned {len(files)} files", *hits]


# --------------------------------------------------------------------------- REI / forbidden constructs (heuristic)
_REI_PATTERN = re.compile(
    r"(countdown|safe[_\- ]?to[_\- ]?enter|re-?entry[_\- ]?(timer|expir|clear)|rei[_\- ]?(timer|expir|ends?|until|remaining)|may[_\- ]?re-?enter)",
    re.I,
)
_FUZZY_PATTERN = re.compile(r"\b(levenshtein|difflib|SequenceMatcher|rapidfuzz|fuzzywuzzy|thefuzz|jellyfish|get_close_matches)\b", re.I)
_TRANSLATE_PATTERN = re.compile(r"\b(googletrans|deep_translator|translate\.googleapis|boto3.*translate|openai|anthropic|MarianMT)\b", re.I)


def forbidden_constructs() -> Result:
    """Heuristic scan. A clean result means 'no matches for these patterns', not 'proven safe'."""
    hits: list[str] = []
    scanned = 0
    for d in ("pipeline/ev_pipeline", "app/src", "mcp"):
        base = ROOT / d
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.suffix not in {".py", ".ts", ".tsx"} or SKIP_PARTS & set(p.parts):
                continue
            scanned += 1
            rel = p.relative_to(ROOT).as_posix()
            for n, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if _REI_PATTERN.search(line):
                    hits.append(f"{rel}:{n}: REI/re-entry timing construct (Rule G): {line.strip()[:80]}")
                if "ev_pipeline/match" in rel or "ev_pipeline/guide" in rel:
                    if _FUZZY_PATTERN.search(line):
                        hits.append(f"{rel}:{n}: fuzzy/similarity matching is forbidden in match/guide: {line.strip()[:80]}")
                if _TRANSLATE_PATTERN.search(line):
                    hits.append(f"{rel}:{n}: translation/LLM client is forbidden: {line.strip()[:80]}")
    if scanned == 0:
        return True, [f"{NOTHING}: no source files in scope"]
    return not hits, [f"scanned {scanned} files (heuristic pattern scan)", *hits]


# --------------------------------------------------------------------------- G1 results integrity + gate
def read_g1_decision() -> str | None:
    if not G1_RESULTS.exists():
        return None
    try:
        return json.loads(G1_RESULTS.read_text(encoding="utf-8")).get("decision")
    except (json.JSONDecodeError, OSError):
        return None


def g1_results_integrity() -> Result:
    if not G1_RESULTS.exists():
        return True, [f"{NOTHING}: g1-results.json does not exist (G1 not run)"]
    try:
        r = json.loads(G1_RESULTS.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return False, [f"g1-results.json invalid JSON: {exc}"]
    problems: list[str] = []
    decision = r.get("decision")
    m = r.get("metrics") or {}
    if decision not in DECISIONS:
        problems.append(f"decision {decision!r} not in {sorted(DECISIONS)}")
    # An INCOMPLETE run legitimately has no gold hash and no coverage yet (human annotation pending); other decisions need both.
    required = ("runId", "corpusManifestSha256", "engineVersion", "corpusVersion") + (() if decision == "INCOMPLETE" else ("goldSha256",))
    for f in required:
        if not r.get(f):
            problems.append(f"missing {f}")
    crit, neg, cov = m.get("criticalErrors"), m.get("negationErrors"), m.get("coverage")
    if decision == "INCOMPLETE" and cov is None and isinstance(crit, (int, float)) and isinstance(neg, (int, float)):
        pass
    elif not all(isinstance(x, (int, float)) for x in (crit, neg, cov)):
        problems.append("metrics.criticalErrors/negationErrors/coverage must be numbers")
    else:
        if (crit > 0 or neg > 0) and decision != "NO_GO":
            problems.append(f"criticalErrors={crit} negationErrors={neg} but decision={decision} (must be NO_GO, docs/16 §8)")
        if decision == "PASS":
            if cov < 0.60:
                problems.append(f"decision PASS but coverage={cov} < 0.60")
            if not G1_AUDIT.exists():
                problems.append("decision PASS but benchmark/g1/audit/audit.jsonl is missing (human audit incomplete)")
            if not G1_GOLD_DIR.exists() or not list(G1_GOLD_DIR.glob("*.jsonl")):
                problems.append("decision PASS but no gold files exist")
    return not problems, [f"decision={decision}", *problems]


def _task_phase_numbers(payload: Any) -> list[int]:
    """Find leading task numbers (e.g. '2.1 Template engine' -> 2) under keys whose name contains 'task'."""
    found: list[int] = []

    def walk(node: Any, under_task: bool) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, under_task or "task" in str(k).lower())
        elif isinstance(node, list):
            for v in node:
                walk(v, under_task)
        elif isinstance(node, str) and under_task:
            m = re.match(r"^\s*(?:task\s*)?(\d+)(?:\.\d+)*\b", node, re.I)
            if m:
                found.append(int(m.group(1)))

    walk(payload, False)
    return found


def _task_text(payload: Any) -> str:
    """Flatten task-related payload values for capability classification. The real PreTaskExec payload is still captured as evidence."""
    parts: list[str] = []

    def walk(node: Any, under_task: bool = False) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                is_task = under_task or "task" in str(k).lower() or "capability" in str(k).lower()
                if is_task and isinstance(v, (str, int, float)):
                    parts.append(str(v))
                walk(v, is_task)
        elif isinstance(node, list):
            for v in node:
                walk(v, under_task)
        elif under_task and isinstance(node, (str, int, float)):
            parts.append(str(node))

    walk(payload)
    return " ".join(parts).casefold()


def g1_gate(payload: Any) -> tuple[int, list[str]]:
    """Capability-specific G1 gate (ADR-001). Exit 2 blocks Guide worker publication/claims, not independent infrastructure."""
    decision = read_g1_decision()
    text = _task_text(payload)
    phases = _task_phase_numbers(payload)
    if not text and not phases:
        return 0, [
            "GATE_NOT_ENFORCED: could not identify a task/capability in the PreTaskExec payload. "
            "Payload saved to docs/kiro-evidence/pretask-payload.json. Infrastructure may proceed, but package validation still "
            f"blocks Guide-derived worker Spanish unless G1=PASS (current decision {decision!r})."
        ]
    guide_release_markers = (
        "capability:guide-release", "guide publish", "guide publication", "publish guide", "guide-derived worker",
        "guide worker display", "guide release claim", "record g1 pass", "set g1 pass",
    )
    guide_release = any(m in text for m in guide_release_markers)
    if guide_release and decision != "PASS":
        return 2, [
            f"BLOCKED: Guide worker publication/claim requires G1 decision PASS, found {decision!r}. "
            "The 60% threshold, human verification and audit requirements are unchanged (ADR-001)."
        ]
    if decision == "NO_GO" and ("guide" in text or "matcher" in text):
        return 2, ["BLOCKED: G1=NO_GO stops the Guide matching capability. Independent product infrastructure may continue (ADR-001)."]
    return 0, [
        f"Capability task allowed with G1={decision!r}. This does not authorize Guide-derived worker publication and does not imply G1 PASS."
    ]


def g1_regression() -> Result:
    if not G1_BASELINE.exists() or not G1_GOLD_DIR.exists() or not list(G1_GOLD_DIR.glob("*.jsonl")):
        return True, [f"{NOTHING}: G1 gold and/or baseline.json absent; regression benchmark NOT RUN"]
    code, out = _run([sys.executable, "-m", "ev_pipeline.cli", "bench", "g1", "--regression"], ROOT / "pipeline", 880)
    return code == 0, [f"ev bench g1 --regression exit={code}", *_tail(out)]


# --------------------------------------------------------------------------- .kiro config validation
HOOK_TRIGGERS = {
    "SessionStart", "Stop", "UserPromptSubmit", "PreToolUse", "PostToolUse", "PermissionRequest",
    "PostFileCreate", "PostFileSave", "PostFileDelete", "PreTaskExec", "PostTaskExec",
}
STEERING_MODES = {"always", "fileMatch", "manual", "auto"}


def _front_matter(text: str) -> tuple[dict[str, Any] | None, str]:
    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return None, text
    end = text.find("\n---", 4)
    if end == -1:
        return None, text
    block = text[4:end]
    data: dict[str, Any] = {}
    for line in block.splitlines():
        if ":" in line and not line.startswith((" ", "-")):
            k, _, v = line.partition(":")
            v = v.strip()
            if v.startswith("["):
                try:
                    v = json.loads(v)  # type: ignore[assignment]
                except json.JSONDecodeError:
                    pass
            data[k.strip()] = v
    return data, text[end + 4 :]


def kiro_config() -> Result:
    """Structural validation against the documented formats (kiro.dev docs, IDE 1.5.11). Not an official Kiro validator."""
    kiro = ROOT / ".kiro"
    problems: list[str] = []
    notes: list[str] = []
    gi = ROOT / ".gitignore"
    if gi.exists() and re.search(r"^\s*/?\.kiro/?\s*$", gi.read_text(encoding="utf-8"), re.M):
        problems.append(".gitignore ignores .kiro (forbidden)")
    # steering
    for p in sorted((kiro / "steering").glob("*.md")):
        fm, _ = _front_matter(p.read_text(encoding="utf-8"))
        rel = p.relative_to(ROOT).as_posix()
        if fm is None:
            notes.append(f"{rel}: no front matter (defaults to inclusion: always)")
            continue
        mode = fm.get("inclusion", "always")
        if mode not in STEERING_MODES:
            problems.append(f"{rel}: inclusion {mode!r} invalid")
        if mode == "fileMatch" and not fm.get("fileMatchPattern"):
            problems.append(f"{rel}: fileMatch requires fileMatchPattern")
        if mode == "auto" and not (fm.get("name") and fm.get("description")):
            problems.append(f"{rel}: auto requires name and description")
    # specs
    for d in sorted((kiro / "specs").glob("*")):
        if not d.is_dir():
            continue
        names = {p.name for p in d.iterdir()}
        base = {"design.md", "tasks.md"}
        if not ({"requirements.md"} <= names or {"bugfix.md"} <= names):
            problems.append(f"{d.name}: needs requirements.md or bugfix.md")
        for f in base:
            if f not in names:
                problems.append(f"{d.name}: missing {f}")
    # hooks
    for p in sorted((kiro / "hooks").glob("*.json")) if (kiro / "hooks").exists() else []:
        rel = p.relative_to(ROOT).as_posix()
        try:
            doc = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: invalid JSON {exc}")
            continue
        if doc.get("version") != "v1" or not isinstance(doc.get("hooks"), list):
            problems.append(f"{rel}: needs version 'v1' and hooks[]")
            continue
        for h in doc["hooks"]:
            n = h.get("name", "<unnamed>")
            if h.get("trigger") not in HOOK_TRIGGERS:
                problems.append(f"{rel}:{n}: trigger {h.get('trigger')!r} not in documented set")
            act = h.get("action") or {}
            if act.get("type") not in {"command", "agent"}:
                problems.append(f"{rel}:{n}: action.type must be command|agent")
            if act.get("type") == "command" and not act.get("command"):
                problems.append(f"{rel}:{n}: command action needs command")
            if act.get("type") == "agent" and not act.get("prompt"):
                problems.append(f"{rel}:{n}: agent action needs prompt")
            if "matcher" in h:
                try:
                    re.compile(h["matcher"])
                except re.error as exc:
                    problems.append(f"{rel}:{n}: matcher is not a valid regex: {exc}")
            cmd = act.get("command", "")
            m = re.search(r"scripts/kiro_hook\.py\s+(\S+)", cmd)
            if m:
                sys.path.insert(0, str(ROOT / "scripts"))
                import kiro_hook  # noqa: PLC0415

                if m.group(1) not in kiro_hook.SUBCOMMANDS:
                    problems.append(f"{rel}:{n}: unknown subcommand {m.group(1)!r}")
    # agents
    for p in sorted((kiro / "agents").glob("*.md")) if (kiro / "agents").exists() else []:
        fm, body = _front_matter(p.read_text(encoding="utf-8"))
        rel = p.relative_to(ROOT).as_posix()
        if fm is None:
            problems.append(f"{rel}: Markdown agents need YAML front matter")
            continue
        if not fm.get("name") or not fm.get("description"):
            problems.append(f"{rel}: name and description required")
        if fm.get("name") and fm["name"] != p.stem:
            problems.append(f"{rel}: name {fm['name']!r} should equal the file name {p.stem!r}")
        if not body.strip():
            problems.append(f"{rel}: empty system prompt body")
        text = p.read_text(encoding="utf-8")
        for ref in re.findall(r"file://\./?([^\s\"']+)", text) + re.findall(r"file://((?:\.kiro|docs|pipeline|data|benchmark)[^\s\"']*)", text):
            if "*" in ref:
                continue
            if not (ROOT / ref).exists() and not (p.parent / ref).exists():
                problems.append(f"{rel}: resource {ref} does not exist")
    return not problems, [*notes, *problems] if (problems or notes) else ["structure OK"]
