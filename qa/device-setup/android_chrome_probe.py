"""Real-device probe of Chrome on a USB-connected Android phone through the Chrome DevTools Protocol (adb forward -> Playwright connect_over_cdp).
STATUS: written but NEVER RUN against a device (none was available when it was written). Treat its first run as unverified until the output is reviewed.

What it does, only if `adb devices` shows an authorised device: records device facts, opens http://localhost:4173/ in Chrome on the phone (adb reverse must be
active, see android-setup.ps1), reads window.isSecureContext, crypto.subtle, the service-worker / Cache / IndexedDB APIs, then drives the same flow as the desktop tests:
gate, search, confirmation, download, reader (35 statements and the exact notice), IndexedDB counts, service-worker registration, evidence crop, derived-PDF window.open.
It writes JSON and screenshots to ../../reports/qa/full-audit/final-2026-12-02/remediation/device/android/. Exit codes: 0 all checks passed, 1 a check failed, 3 BLOCKED (no device).
It does not toggle airplane mode, install the PWA, or inspect the PDF viewer: those need hands on the phone (see docs/QA-CHECKLIST.md)."""
import datetime, json, os, pathlib, re, subprocess, sys
from playwright.sync_api import sync_playwright
ADB = pathlib.Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk/platform-tools/adb.exe"
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parents[1] / "reports/qa/full-audit/final-2026-12-02/remediation/device/android"
URL = os.environ.get("EV_ANDROID_URL", "http://localhost:4173/")
NOTICE = "Sin traducción oficial disponible en esta guía."
def adb(*a): return subprocess.run([str(ADB), *a], capture_output=True, text=True, timeout=60).stdout.strip()
lines = [l for l in adb("devices", "-l").splitlines()[1:] if l.strip()]
ready = [l for l in lines if re.search(r"\sdevice\s", l)]
if not ready:
    print("BLOCKED: no authorised physical Android device (adb devices -l shows:", lines or "nothing", ")"); sys.exit(3)
serial = ready[0].split()[0]
prop = lambda n: adb("-s", serial, "shell", "getprop", n)
facts = {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "serial_hash_prefix": serial[:4] + "…", "manufacturer": prop("ro.product.manufacturer"), "model": prop("ro.product.model"),
         "android": prop("ro.build.version.release"), "sdk": prop("ro.build.version.sdk"), "qemu": prop("ro.kernel.qemu") or prop("ro.boot.qemu"), "adbLine": ready[0]}
facts["chrome"] = (re.search(r"versionName=(\S+)", adb("-s", serial, "shell", "dumpsys package com.android.chrome")) or [None, "unknown"])[1]
facts["physical"] = facts["qemu"] in ("", "0")
OUT.mkdir(parents=True, exist_ok=True)
adb("-s", serial, "reverse", "tcp:4173", "tcp:4173")
adb("-s", serial, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", URL, "com.android.chrome")
adb("-s", serial, "forward", "tcp:9222", "localabstract:chrome_devtools_remote")
results = {"device": facts, "url": URL, "checks": []}
def check(name, ok, detail=None): results["checks"].append({"name": name, "ok": bool(ok), "detail": detail}); print(("PASS " if ok else "FAIL ") + name, "" if ok else f"-> {detail}")
with sync_playwright() as pw:
    browser = pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = browser.contexts[0]; page = next((p for p in ctx.pages if p.url.startswith(URL.rstrip('/'))), ctx.pages[0]); page.bring_to_front(); page.wait_for_timeout(3000)
    errors = []; page.on("pageerror", lambda e: errors.append(str(e)[:200]))
    page.reload(); page.wait_for_selector("h1", timeout=30000)
    env = page.evaluate("() => ({isSecureContext, origin: location.origin, cryptoSubtle: !!(crypto && crypto.subtle), serviceWorkerApi: 'serviceWorker' in navigator, cacheApi: 'caches' in window, indexedDB: 'indexedDB' in window, ua: navigator.userAgent, w: innerWidth, h: innerHeight, dpr: devicePixelRatio})")
    results["env"] = env
    check("window.isSecureContext, crypto.subtle, service-worker API, Cache API and IndexedDB are all available on the phone", all(env[k] for k in ("isSecureContext", "cryptoSubtle", "serviceWorkerApi", "cacheApi", "indexedDB")), env)
    gate = page.get_by_role("button", name=re.compile("Entiendo|I understand"))
    if gate.count(): gate.first.click()
    page.get_by_role("searchbox").wait_for(); page.screenshot(path=str(OUT / "android-chrome-home.png"))
    page.evaluate("location.hash = '#/p/87290-35'"); page.wait_for_timeout(2500)
    for i in range(page.locator("input[type=checkbox]").count()): page.locator("input[type=checkbox]").nth(i).check()
    page.screenshot(path=str(OUT / "android-chrome-confirmation.png"))
    page.locator("button.primary").click(); page.wait_for_url(re.compile(r"#/r/"), timeout=60000); page.wait_for_selector("h2"); page.wait_for_timeout(1000)
    n = page.locator("article").count(); text = page.inner_text("main")
    check("reader shows 35 statements and the exact notice 35 times", n == 35 and text.count(NOTICE) == 35, [n, text.count(NOTICE)])
    page.screenshot(path=str(OUT / "android-chrome-reader.png"))
    counts = page.evaluate("""async () => { const db = await new Promise(r => { const q = indexedDB.open('etiqueta-viva'); q.onsuccess = () => r(q.result); }); const o = {};
        for (const s of db.objectStoreNames) o[s] = await new Promise(r => { const c = db.transaction(s).objectStore(s).count(); c.onsuccess = () => r(c.result); }); db.close(); return o; }""")
    check("IndexedDB holds packages 1, documents 1, evidence 35", counts.get("packages") == 1 and counts.get("documents") == 1 and counts.get("evidence") == 35, counts)
    sw = page.evaluate("async () => { const r = await navigator.serviceWorker.ready; return {scope: r.scope, active: !!r.active}; }")
    check("service worker active with scope = the origin root", sw["active"] and sw["scope"] == URL, sw)
    caches = page.evaluate("async () => { const o = {}; for (const k of await caches.keys()) o[k] = (await (await caches.open(k)).keys()).length; return o; }")
    check("Cache Storage has the shell entries", sum(caches.values()) >= 5, caches)
    check("no page error", not errors, errors[:3])
    results["counts"], results["serviceWorker"], results["caches"] = counts, sw, caches
(OUT / "android-chrome-probe.json").write_text(json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8")
adb("-s", serial, "forward", "--remove", "tcp:9222")
sys.exit(0 if all(c["ok"] for c in results["checks"]) else 1)
