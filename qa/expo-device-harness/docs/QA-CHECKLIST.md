# Mobile QA checklist (real devices, synthetic data only)

Use one copy of `RESULTS-TEMPLATE.md` per device and environment. Result states: **PASS**, **FAIL**, **BLOCKED**, **NOT TESTED**, **NOT APPLICABLE**. Mark PASS only for what you actually saw on the physical device. A desktop browser, an emulator or a different environment never fills in another column.

## Environments (keep the results separate)

| Id | Environment | Needs |
|---|---|---|
| A-EXPO | Android, Expo Go WebView (harness) | `EXPO_PUBLIC_TARGET_URL` reachable from the phone |
| A-CHROME | Android, Chrome browser tab | `adb reverse tcp:4173 tcp:4173` and `http://localhost:4173/` (secure context); see `../../device-setup/README.md` |
| A-PWA | Android, app installed from Chrome (Add to Home Screen / Install app) | the same secure origin |
| I-EXPO | iPhone, Expo Go WebView (harness) | as A-EXPO |
| I-SAFARI | iPhone, Safari tab | `https://<PC-IP>:8443/` with the temporary test CA installed AND trusted by the phone owner (`../../device-setup/IOS-CERTIFICATE-STEPS.md`) |
| I-PWA | iPhone, Add to Home Screen web app | an HTTPS origin |

Before every run record: date and time, tester, device model, OS version, browser or Expo Go version, the URL (and whether it is `https:` or `http:`), the `isSecureContext` value shown in the harness log (`environment` entry), the product build (`app/dist/index.html` SHA-256), and whether the network is Wi-Fi, mobile data or airplane mode. EPA must stay blocked: in the harness, EPA is refused; in Chrome/Safari do not tap "Abrir documento original" on the Lannate page.

## Scenarios (the same on every environment)

| # | Scenario | Steps | What counts as PASS | Secure origin needed? |
|---|---|---|---|---|
| 1 | Initial load | Open the URL | The Spanish limitations gate "Antes de empezar" appears, no blank page, no `Cargando…` left after load, no overflow, footer disclaimer and REI note visible | no |
| 2 | Limitations gate | Tap *Entiendo*; reload | Gate disappears and stays accepted after reload/relaunch | no |
| 3 | Language switch | Tap *English*, then *Español* | All UI text switches; the notice `Sin traducción oficial disponible en esta guía.` stays Spanish in both | no |
| 4 | Search Paraquat | Type `paraquat`, Enter / tap *Buscar* | One result: WILLOWOOD PARAQUAT CONCENTRATE, EPA 87290-35; nothing preselected; keyboard does not hide the result | yes (catalog verification uses `crypto.subtle`) |
| 5 | Identity confirmation | Open the result; tap confirm with no check box (must refuse); tick both; confirm | Refusal then reader opens; DANGER and "Plaguicida de uso restringido" shown prominently; confirm button reachable by scrolling (note how far) | yes |
| 6 | Reader, 35 statements | Scroll the whole reader; count | PRECAUTIONARY, PPE, FIRST AID; 35 articles; every one shows English text, the exact notice and the chip `Pendiente de revisión humana`; no Spanish safety wording; no `(cid:` | yes |
| 7 | No unapproved Spanish | Look for any Spanish pesticide-safety sentence, Spanish crop or full bilingual page | none present (Spanish UI chrome and the exact notice are expected) | yes |
| 8 | Evidence crops | Tap *Verlo en la etiqueta* on at least 5 statements across sections, then all 35 if time allows | English crop image appears each time, readable at normal zoom | yes |
| 9 | Derived PDF opens | Tap *Abrir extracto de la etiqueta principal* | The 40-page derived PDF displays (harness: record the `open-window` log line and what happened after *Load in this view*) | yes |
| 10 | PDF navigation | Scroll through pages; jump forward and back; pinch-zoom in and out; rotate | Page 1 AND later pages (at least 20 and 40) display; zoom works; back to the app works. **Page 1 alone is not a PASS.** Record page count shown | yes |
| 11 | IndexedDB persistence | After a download run *IDB census* (harness) or check in the browser's dev tools | `packages 1`, `documents 1`, `evidence 35`, `queue 0` | yes |
| 12 | Force-close and relaunch | Swipe the app/browser away; reopen the same way | Saved product still listed; reader opens; census counts unchanged | yes |
| 13 | Offline access | Download online; close the app; turn **airplane mode** on; reopen | Home loads; saved product listed; reader, 35 statements, evidence crops and the derived PDF open; record every network-dependent failure. (Expo Go result does not prove browser/PWA offline) | yes |
| 14 | Failed download | With airplane mode on, confirm an **unsaved** product (Lannate `61842-55`); or interrupt a download | A defined message ("No hay conexión…" or "No se pudo completar la descarga…"), nothing half-stored, no hang | yes |
| 15 | Retry and Cancel | Open home after a failed download (note whether the "Descarga pendiente" card shows without reload); restore network; Retry; repeat and Cancel | Card with *Reintentar*/*Cancelar*; Retry completes the download; Cancel clears it; no automatic retry when the network returns | yes |
| 16 | Orientation | Rotate to landscape and back on home, confirmation, reader, evidence, PDF | No clipped text, no horizontal scroll, buttons reachable, state preserved | no |
| 17 | Small-screen confirm button | Open the confirmation page on the smallest phone | Record how many screens down the *Sí, es mi producto* button is; it must be reachable and not covered by browser UI | no |
| 18 | Back button / gestures | Android system Back, iOS edge swipe | No dead end, no unexpected exit, route state sensible | no |

## Extra scenarios, browsers and installed apps only (C = Android Chrome, D = iOS Safari)

| # | Scenario | Steps | PASS |
|---|---|---|---|
| C1/D1 | Service worker | After first load, open the page's dev tools (Android: desktop Chrome `chrome://inspect` over USB; iOS: needs a Mac with Web Inspector) or rely on scenario 13 | Registration scope = the app directory; shell cached |
| C2/D2 | Installation | Android: Chrome menu *Install app* / *Add to Home screen*. iOS: Share, *Add to Home Screen* | Icon (the app's SVG icon may not be used by every platform: record what appears) and name appear; app launches standalone from the home screen; start screen is the app, not a blank page |
| C3/D3 | Installed app, offline | Launch the installed app in airplane mode after a download | Same as scenario 13 |
| C4/D4 | Recovery | Turn network back on in the installed app/browser | No stuck state; a second download works; catalog refresh does not break saved products |
| C5/D5 | Storage eviction awareness | Note iOS Safari's storage policy on the site (browser tab vs Home Screen app) after a few days if you can; record only what you observe | observation only |

## PDF compatibility notes to capture (scenarios 9 and 10)

For each environment record: PDF displayed inline / downloaded / blank / error; pages reachable (1, 20, 40); zoom range; whether the viewer has its own page selector; rotation behaviour; whether the back gesture returns to the reader; whether a **download** happened without user intent. On Android System WebView (Expo Go) a blob PDF may not render at all; that is a finding for Expo Go only and must not be reported as a product failure in Chrome.

## Evidence to keep

Screenshots (system screenshot: Android power + volume down; iPhone side + volume up) named `<env>-<scenario>-<result>.png`; the harness **Log** text via *Share*; the *IDB census* output; short notes of what you tapped. Never edit screenshots. Do not post synthetic or real credentials.

## PDF through the real browser (separate from Expo Go)

In Android Chrome and iOS Safari (not only in the harness): tap *Abrir extracto…*; record whether a new tab opened with a `blob:` URL, whether the PDF is displayed inline, offered as a download or blank; scroll through pages 1, 20 and 40; pinch-zoom; use the viewer's page controls if any; return to the app with the browser Back control; repeat in the installed app (A-PWA / I-PWA). Record the Chrome or Safari version. A blob PDF that works in Safari does not prove it works in Expo's WKWebView, and the reverse is also true.
