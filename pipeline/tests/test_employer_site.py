"""Employer QR cards and static site assembly (SAFE-018). SYNTHETIC index data only."""
# ruff: noqa: E501

from __future__ import annotations

import base64
import json
import re
from pathlib import Path

import pytest

from ev_pipeline.employer import cards
from ev_pipeline.employer.cards import QrError, build_employer_page, decode_png, deep_link, qr_png
from ev_pipeline.site import build_site, shell_files

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "app" / "tests" / "fixtures"
BASE = "https://example.org/etiqueta"


def index(**kw) -> dict:
    idx = json.loads((FIX / "index.json").read_text(encoding="utf-8"))
    idx.update(kw)
    return idx


# ------------------------------------------------------------------ links
def test_deep_link_opens_identity_confirmation_not_the_reader() -> None:
    u = deep_link(BASE, "61842-55")
    assert u == "https://example.org/etiqueta/#/p/61842-55?qr=1" and "#/r/" not in u


def test_trailing_slash_in_the_base_is_normalised() -> None:
    assert deep_link(BASE + "/", "1-1") == deep_link(BASE, "1-1")


@pytest.mark.parametrize("base", ["javascript:alert(1)", "https://exa mple.org", "https://example.org/a b", "ftp://x.org", "//x.org", "https://x.org/\"onload=", "", "https://x.org/<script>"])
def test_unsafe_base_urls_are_refused(base: str) -> None:
    with pytest.raises(ValueError):
        deep_link(base, "1-1")


@pytest.mark.parametrize("pid", ["", "abc", "61842-55\"><script>", "1-1/../x", "1;2", "123456789-1", "352384"])
def test_only_epa_registration_numbers_become_links(pid: str) -> None:
    with pytest.raises(ValueError):
        deep_link(BASE, pid)


# ------------------------------------------------------------------ QR round trip
@pytest.mark.parametrize("pid", ["352-384", "61842-55", "432-1234-5678", "1-1", "100-1295"])
def test_every_qr_decodes_back_to_exactly_its_link(pid: str) -> None:
    url = deep_link(BASE, pid)
    assert decode_png(qr_png(url)) == url


def test_qr_png_is_a_png_with_a_quiet_zone() -> None:
    png = qr_png(deep_link(BASE, "1-1"))
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    pad = cards.BORDER * cards.QR_MODULE_PX
    assert (img[:pad, :] == 255).all() and (img[:, :pad] == 255).all() and (img[-pad:, :] == 255).all()


def test_a_qr_that_does_not_read_back_fails_the_build(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cards, "decode_png", lambda _png: "https://evil.example/")
    with pytest.raises(QrError, match="round trip"):
        qr_png(deep_link(BASE, "1-1"))


def test_a_damaged_qr_does_not_decode_to_the_original() -> None:
    import cv2
    import numpy as np

    url = deep_link(BASE, "61842-55")
    img = cv2.imdecode(np.frombuffer(qr_png(url), np.uint8), cv2.IMREAD_GRAYSCALE)
    img[40:140, 40:140] = 255 - img[40:140, 40:140]  # wipe a finder pattern
    ok, buf = cv2.imencode(".png", img)
    assert ok and decode_png(buf.tobytes()) != url


# ------------------------------------------------------------------ the printable page
def page(**kw) -> str:
    return build_employer_page(index(**kw), BASE)


def test_page_states_that_it_is_companion_material_in_both_languages_and_names_the_law() -> None:
    p = page()
    assert "Companion material only" in p and "never replace" in p and "legally required" in p
    assert cards.FOOTER_EN in p and cards.FOOTER_ES in p


def test_page_does_not_calculate_or_confirm_rei_or_wps_clearance() -> None:
    p = page().lower()
    assert "does not calculate or confirm re-entry" in p
    for banned in ("safe to enter", "cleared", "clearance granted", "you may enter", "rei expires", "entry allowed"):
        assert banned not in p, banned


def test_page_has_no_script_and_a_strict_csp() -> None:
    p = page()
    assert "<script" not in p.lower() and "default-src 'none'" in p and "onerror" not in p.lower() and "onclick" not in p.lower()


def test_hostile_product_names_are_escaped() -> None:
    idx = index()
    idx["products"][0]["name"] = '<img src=x onerror=alert(1)> "Q" & Co'
    p = build_employer_page(idx, BASE)
    assert "<img src=x" not in p and "&lt;img src=x onerror=alert(1)&gt;" in p


def test_every_qr_embedded_in_the_page_reads_back_to_its_products_link() -> None:
    p = page()
    imgs = re.findall(r'src="data:image/png;base64,([^"]+)"', p)
    assert len(imgs) == len(index()["products"]) == 1
    assert decode_png(base64.b64decode(imgs[0])) == deep_link(BASE, "61842-55")
    assert deep_link(BASE, "61842-55") in p


def test_synthetic_data_is_watermarked_and_warned_about() -> None:
    p = page()
    assert "DEMONSTRATION DATA" in p and "watermark" in p and "(DEMO)" in p


def test_coverage_is_listed_per_source_and_never_as_one_percentage() -> None:
    p = page()
    assert "guideExact 1" in p and "humanReviewed 1" in p and "not combined into one percentage" in p
    assert "%" not in re.sub(r"<style>.*?</style>", "", p, flags=re.S)


def test_an_incomplete_label_is_flagged_on_the_page() -> None:
    idx = index()
    idx["products"][0]["labels"][0]["complete"] = False
    assert "some label pages unreadable" in build_employer_page(idx, BASE)


def test_an_empty_catalog_gives_an_honest_empty_page() -> None:
    p = build_employer_page({"products": []}, BASE)
    assert "No products have been published." in p and "data:image/png" not in p


# ------------------------------------------------------------------ no clearance logic anywhere in the product code
def test_no_rei_or_wps_clearance_logic_exists_in_app_or_employer_code() -> None:
    pat = re.compile(r"(compute|calc\w*|check|is|can|may)(REI|Reentry|ReEntry|Clearance|SafeToEnter|Cleared)|clearance\s*=|reiHours|reiExpires", re.I)
    files = [*(ROOT / "app" / "src").rglob("*.js"), ROOT / "app" / "sw.js", *(ROOT / "pipeline" / "ev_pipeline" / "employer").rglob("*.py"),
             *(ROOT / "pipeline" / "ev_service").rglob("*.py"), *(ROOT / "pipeline" / "ev_service" / "console").rglob("*.js")]
    assert files
    hits = [f"{f.name}: {m.group(0)}" for f in files for m in pat.finditer(f.read_text(encoding="utf-8"))]
    assert hits == []


# ------------------------------------------------------------------ static site
@pytest.fixture
def published(tmp_path: Path) -> Path:
    import shutil

    pub = tmp_path / "published"
    pub.mkdir()
    shutil.copy2(FIX / "index.json", pub / "index.json")
    shutil.copytree(FIX / "packages", pub / "packages")
    return pub


def test_site_has_the_shell_the_data_and_the_employer_page_but_no_tests(published: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    res = build_site(published, out, BASE)
    assert res["products"] == 1 and res["synthetic"] is True
    for rel in ("index.html", "sw.js", "manifest.webmanifest", "src/main.js", "css/app.css", "data/index.json", "employer/index.html", "build-info.json"):
        assert (out / rel).is_file(), rel
    assert not (out / "tests").exists() and not list(out.rglob("*.test.mjs"))
    assert (out / "data" / "index.json").read_bytes() == (published / "index.json").read_bytes()
    assert [p.name for p in (out / "data" / "packages").rglob("*.json")] == [p.name for p in (published / "packages").rglob("*.json")]


def test_build_info_lists_the_shell_and_its_version_follows_the_content(published: Path, tmp_path: Path) -> None:
    a = tmp_path / "a"
    info = json.loads((a / "build-info.json").read_text(encoding="utf-8")) if build_site(published, a, BASE) else {}
    assert "index.html" in info["files"] and "src/main.js" in info["files"] and "sw.js" not in info["files"] and "build-info.json" not in info["files"]
    assert all((a / f).exists() for f in info["files"] if f != "./") and re.fullmatch(r"[0-9a-f]{12}", info["version"])
    b = tmp_path / "b"
    build_site(published, b, BASE)
    assert json.loads((b / "build-info.json").read_text(encoding="utf-8"))["version"] == info["version"]  # deterministic
    alt = tmp_path / "alt_app"
    import shutil

    shutil.copytree(ROOT / "app", alt, ignore=shutil.ignore_patterns("tests", "node_modules", "build-info.json"))  # same exclusions as build_site
    (alt / "css" / "app.css").write_text((alt / "css" / "app.css").read_text(encoding="utf-8") + "\n/* changed */", encoding="utf-8")
    c = tmp_path / "c"
    build_site(published, c, BASE, app_dir=alt)
    assert json.loads((c / "build-info.json").read_text(encoding="utf-8"))["version"] != info["version"]


def test_the_legacy_service_worker_cannot_be_registered_by_any_page(published: Path, tmp_path: Path) -> None:
    """N1 closeout (DEC-026). This legacy builder copies app/sw.js, but the only code that registers it is the legacy
    app/src/main.js, and no page in the app or in this builder's output loads that script. The supported release is the Vite
    build (app/dist), checked separately by app/scripts/verify-precache.mjs."""
    register_sw = re.compile(r"register\(\s*['\"](\./)?sw\.js['\"]")
    registrants = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "app" / "src").rglob("*")
                         if p.is_file() and p.suffix in {".js", ".ts", ".tsx"} and register_sw.search(p.read_text(encoding="utf-8")))
    assert registrants == ["app/src/main.js"]
    app_index = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    assert "/src/main.tsx" in app_index and "main.js" not in app_index and "sw.js" not in app_index
    out = tmp_path / "site"
    build_site(published, out, BASE)
    pages = {p.relative_to(out).as_posix(): p.read_text(encoding="utf-8") for p in out.rglob("*.html")}
    assert "index.html" in pages and "employer/index.html" in pages
    loaders = [name for name, text in pages.items() if re.search(r"main\.js|sw\.js", text)]
    assert loaders == [], loaders


def test_site_without_published_data_still_builds_with_an_empty_catalog(tmp_path: Path) -> None:
    empty = tmp_path / "none"
    empty.mkdir()
    res = build_site(empty, tmp_path / "site", BASE)
    assert res["products"] == 0 and not (tmp_path / "site" / "data" / "index.json").exists()


def test_shell_files_exclude_tests_and_the_worker_itself() -> None:
    files = shell_files(ROOT / "app")
    assert files and not any(f.startswith("tests/") or f == "sw.js" for f in files) and "src/i18n/es.js" in files


def test_worker_app_html_has_a_strict_csp_and_no_inline_script() -> None:
    html = (ROOT / "app" / "index.html").read_text(encoding="utf-8")
    assert "script-src 'self'" in html and "object-src 'none'" in html
    assert not re.search(r"<script(?![^>]*\bsrc=)", html) and "onclick=" not in html


def test_worker_source_never_parses_markup_or_evaluates_code() -> None:
    for f in (ROOT / "app" / "src").rglob("*.js"):
        t = f.read_text(encoding="utf-8")
        for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "XMLHttpRequest"):
            assert banned not in t, f"{f.name}: {banned}"


def test_worker_source_never_contacts_epa_or_any_third_party() -> None:
    for f in [*(ROOT / "app" / "src").rglob("*.js"), ROOT / "app" / "sw.js"]:
        urls = re.findall(r"https?://[^\s'\"`)]+", f.read_text(encoding="utf-8"))
        assert not [u for u in urls if "epa.gov" in u or "ordspub" in u], f"{f.name}: {urls}"
        assert not [u for u in urls if not u.startswith(("http://www.w3.org", "https://www.w3.org"))], f"{f.name}: {urls}"
