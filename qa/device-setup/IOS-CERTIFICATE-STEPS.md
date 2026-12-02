# iPhone: install and trust the temporary test certificate, test, and remove it

For the **iPhone owner**, with the tester present. Apple's own statement of the one step this relies on: a manually installed certificate profile is **not** trusted for SSL automatically; to trust it, go to **Settings > General > About > Certificate Trust Settings** and, under *Enable full trust for root certificates*, turn the certificate on (Apple Support, "Trust manually installed certificate profiles in iOS, iPadOS and visionOS", https://support.apple.com/en-ie/102390). If that switch does not appear, no extra certificate has been installed. The other menu names below (install and removal) are the usual iOS ones and **were not checked against your iOS version**; if something is named differently, follow what your phone shows and tell the tester.

## Before you agree: what you are being asked to do

- Install a **temporary test CA certificate** created today for this test only. It can vouch **only** for IP addresses in the Wi-Fi subnet `172.20.10.0/28`, `127.0.0.1` and `localhost` (a critical name constraint in the certificate), and it expires **2026-12-09**. Its private key stays on the tester's PC, outside any repository.
- While it is trusted, your iPhone would accept certificates this CA issues for those local addresses. Nothing else. Trust it only for the test and **remove it afterwards** (section 4).
- You can stop at any step. If the phone cannot reach the test server, the result is simply "BLOCKED"; do not tap through any certificate warning.
- Do not do this on a phone you are not the owner of, or on a work or school managed phone, unless its administrator agrees.

Write your answer in the results sheet: `Owner consents to installing the temporary test CA:  yes / no   (name, time)`.

## 1. Connectivity check (before installing anything)

Join the same network as the PC (the PC is on this phone's hotspot, or on the same Wi-Fi). Ask the tester to start `serve-ca.mjs` and give you the address, then in **Safari** open `http://<PC-IP>:8090/` (for example `http://172.20.10.12:8090/`). You should see a page "Etiqueta Viva QA temporary test CA" with a SHA-256 fingerprint. If it does not load: record **BLOCKED (cannot reach the PC)**, note what Safari shows, and stop.

## 2. Install and trust

1. Compare the fingerprint on that page with the one the tester gives you from `public/fingerprints.txt` (for the current CA: `4EF6A8FC…CEB410`, spelled out in full by the tester). **If they differ, stop.**
2. Tap *ev-qa-test-ca.crt*; allow the download of the profile when Safari asks.
3. Open **Settings**. A *Profile Downloaded* entry appears near the top (or go to **Settings > General > VPN & Device Management**). Open it, check the name `EV QA TEMPORARY test CA 2026-12-02 (test only)`, tap **Install**, enter your passcode, confirm.
4. Go to **Settings > General > About > Certificate Trust Settings**. Under *Enable full trust for root certificates*, turn on the switch for `EV QA TEMPORARY test CA …` and confirm the warning.
5. Ask the tester to stop `serve-ca.mjs`.

## 3. Test

In **Safari**, open `https://<PC-IP>:8443/` (for example `https://172.20.10.12:8443/`). The padlock should be intact with no warning. Then follow `../expo-device-harness/docs/QA-CHECKLIST.md` for the environments I-SAFARI and I-PWA (Share > *Add to Home Screen*), and I-EXPO (Expo Go with `EXPO_PUBLIC_TARGET_URL=https://<PC-IP>:8443/`). Keep Safari, the Home Screen app and Expo Go results on separate sheets. For airplane mode: download online first, then close the app, turn airplane mode on, reopen. Note: with the PC on your hotspot, airplane mode also disconnects the PC; that is expected for the offline test, and you turn it off again for the recovery steps.

## 4. Remove the temporary certificate (do this when testing ends)

1. **Settings > General > VPN & Device Management** (older iOS: **Profiles**) > select the profile `EV QA TEMPORARY test CA …` > **Remove Profile** > passcode > confirm. Removing the profile removes the certificate and its trust switch.
2. Check **Settings > General > About > Certificate Trust Settings**: the entry must be gone (or the whole section no longer appears).
3. Delete the downloaded file if it was saved in Files, and the Home Screen web app icon if you added one (long-press > Remove App).
4. Tell the tester it is done. The tester then follows `CLEANUP.md` on the PC.

The certificate expires on its own on 2026-12-09, but expiry is **not** a reason to leave it installed.
