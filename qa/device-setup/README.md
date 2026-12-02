# Device test setup: Android (adb reverse) and iPhone (local HTTPS with a temporary test CA)

Temporary QA tooling next to the Expo harness (`../expo-device-harness/`). It gives phones a **secure origin** for the real Etiqueta Viva app without any public deployment, tunnel, DNS or production change. **Nothing in the product, its tests, manifest or service worker is touched.** No device result exists yet; this folder only prepares and verifies the PC side.

## Status when this was written (2026-12-02)

| Item | Status |
|---|---|
| Android SDK Platform-Tools r37.0.3 (official Google archive, SHA-1 verified against Google's repository index) | installed to `%LOCALAPPDATA%\Android\Sdk\platform-tools`, on the user `Path` (new terminals) |
| Android Studio, emulator | **not installed, not wanted** |
| `adb devices -l` | **no device attached** → Android **BLOCKED** until a physical phone is connected and authorised |
| iPhone reachable? | **not verified.** The PC's Wi-Fi network is named `iPhone` (`172.20.10.12/28`, gateway `172.20.10.1` answers ping), which is *consistent with* an iPhone hotspot; it does not show that the phone can reach this PC or that its owner is present. Only the phone's own browser can prove that |
| Local HTTPS test server | built and verified on the PC (10/10 TLS and header checks with only the test CA trusted; 8/8 desktop-Chrome journey checks; negative control: the handshake fails without the CA). **Stopped.** |
| Certificate installed on any phone | **no. Nothing was installed or trusted on any phone.** |

## Files

| File | Purpose |
|---|---|
| `android-setup.ps1` | lists adb devices, prints model/Android/Chrome/Expo Go versions and whether the phone is real hardware, sets `adb reverse` for 4173 and 8081; `-Cleanup` removes it |
| `android_chrome_probe.py` | drives Chrome **on the USB-connected phone** over the DevTools protocol and records `isSecureContext`, `crypto.subtle`, service worker, Cache API, IndexedDB, product download, reader. **Never run on a device yet; first run is unverified.** Exit 3 = BLOCKED |
| `make-test-certs.py` | creates the temporary name-constrained test CA and the server certificate (SAN = the LAN IP). Private keys go **outside** the repository: `%USERPROFILE%\.etiqueta-viva-qa-tls\` (folder restricted to the current Windows user) |
| `public/` | the PUBLIC certificate files and `fingerprints.txt` (CA fingerprint, server fingerprint, validity). No private key is here |
| `serve-https.mjs` | HTTPS static server for `app/dist` (production `_headers` applied, SPA fallback). Reads the key from outside the repo |
| `verify-https.mjs` | PC-side check: TLS chain trusted only via the test CA, SAN contains the IP, headers, manifest/icon/service worker/PDF content types |
| `serve-ca.mjs` | serves ONLY the public CA file on plain HTTP (port 8090) while the phone's owner installs it; stop it afterwards |
| `IOS-CERTIFICATE-STEPS.md` | what the iPhone owner does, with consent, install, trust, test, removal |
| `CLEANUP.md` | undo everything on the phone and on the PC |

## Android: USB, adb reverse, secure `localhost`

1. On the phone: Settings > About phone, tap *Build number* seven times; Settings > Developer options > turn on *USB debugging*. Plug into the PC with a data cable, unlock the phone, accept *Allow USB debugging?* (tick *Always allow* only on this PC if you wish).
2. PC, in a new PowerShell: `cd qa\device-setup` then `.\android-setup.ps1`. Expect `READY`. If it says BLOCKED, fix what it names; do not skip.
3. Serve the build on loopback only (not the LAN): `cd app` then `npx vite preview --host 127.0.0.1 --port 4173 --outDir dist` (build first with `npm run build` if `dist` is missing).
4. `adb reverse` (done by the script) maps the phone's `localhost:4173` to the PC. In **Chrome on the phone** open `http://localhost:4173/`. `localhost` is a secure context, so `crypto.subtle`, the service worker and the Cache API work.
5. Evidence from the device itself: `python android_chrome_probe.py` (needs the page open in Chrome and the preview server running) writes JSON and screenshots under `reports/qa/full-audit/final-2026-12-02/remediation/device/android/`. It covers environment flags, download, reader, IndexedDB, service worker, Cache Storage. **Everything that needs hands** (PDF scrolling, zoom and page navigation, orientation, force-close, airplane mode, Add to Home Screen, the installed app) is done by the operator following `../expo-device-harness/docs/QA-CHECKLIST.md` and recorded in `docs/RESULTS-TEMPLATE.md`.
6. **Expo Go on Android:** install Expo Go; set `EXPO_PUBLIC_TARGET_URL=http://localhost:4173/` in `../expo-device-harness/.env`; start `npx expo start --lan --clear`; open the project in Expo Go (the script already reversed 8081). In the harness, press *IDB census* and read the *Log* `environment` entry for the same flags. This is the WebView result and is **not** evidence about Chrome, the PWA or the browser's service worker.
7. Stop: Ctrl+C the servers, `.\android-setup.ps1 -Cleanup`.

Do **not** claim the Android device test passed until a physical device has been operated and the results sheet filled with real observations.

## iPhone: local HTTPS with a temporary test CA

**Rules.** The CA is a dedicated, temporary test CA (7 days, name-constrained to this Wi-Fi subnet, `127.0.0.1` and `localhost`, critical constraint). Its private key stays on this PC outside the repository. No production, personal or public certificate is used. **A root certificate is installed on an iPhone only with the phone owner present, informed and consenting** (`IOS-CERTIFICATE-STEPS.md`). If the phone cannot reach the server, the result is **BLOCKED**; never weaken TLS (no "visit this website anyway", no disabling certificate checks).

PC steps (the certificate in `public/` was made for `172.20.10.12`; if `ipconfig` shows another Wi-Fi address now, regenerate):

```powershell
cd qa\device-setup
python make-test-certs.py --ip <PC-Wi-Fi-IP> --subnet <its /28 or /24> --reuse-ca    # same CA, new server certificate: nothing to reinstall on the phone
#   (first time or after expiry: omit --reuse-ca and add --new-ca; the phone then needs the NEW CA)
node serve-https.mjs --host 0.0.0.0 --port 8443          # keep running; build app\dist first
node verify-https.mjs --ip <PC-Wi-Fi-IP> --port 8443      # in a second window: expect 10/10
# only while the phone owner installs the CA:
node serve-ca.mjs --host 0.0.0.0 --port 8090              # then Ctrl+C
```

Connectivity gate before any iPhone test: on the phone, with the owner, open `http://<PC-IP>:8090/` (CA download page) and, once the CA is trusted, `https://<PC-IP>:8443/`. If neither loads, record **BLOCKED** with what the phone shows (a hotspot host phone, client isolation, VPN or the Windows firewall are the usual causes; Windows currently has Node.js inbound allow rules on Private and Public profiles and classifies this network as Private).

For Expo Go on the iPhone: set `EXPO_PUBLIC_TARGET_URL=https://<PC-IP>:8443/`. WKWebView uses the same system trust, so it works only after the test CA is trusted; it is still a WebView result, not a Safari or PWA result.

## Commands cheat sheet

```powershell
.\android-setup.ps1 ; .\android-setup.ps1 -Cleanup
python android_chrome_probe.py
python make-test-certs.py --ip 172.20.10.12 --subnet 172.20.10.0/28
node serve-https.mjs --host 0.0.0.0 --port 8443 ; node verify-https.mjs --ip 172.20.10.12 --port 8443
node serve-ca.mjs --host 0.0.0.0 --port 8090
```

Ports: 4173 (app over adb reverse, loopback), 8443 (HTTPS), 8090 (CA file, temporary), 8081 (Metro). Port 8080 on this PC is already used by another program (`httpd`), which is why the CA download uses 8090.
