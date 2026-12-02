# Unsupported and unverified behaviour

## Not proven by this harness (by design)

- PWA installation, Add to Home Screen, install prompts, the installed app's icon and standalone launch.
- The browser's own service-worker lifecycle, precache and offline caching (Chrome, Safari). Expo Go uses the Android System WebView / iOS WKWebView, whose service-worker and storage behaviour differs from the browsers (iOS WKWebView in a host app may not support service workers at all). Only the real browsers, and the installed apps, can answer these.
- Browser-specific storage policies (iOS Safari eviction, Android site-data rules).
- Native or production-app behaviour. The product is a web app; there is no native build.
- GATE-002. It stays open until airplane-mode behaviour is verified on physical devices in the relevant browser/PWA environments, and then it is the owner's decision.
- Anything about EPA: requests are blocked or unavailable in every test.

## Technical limits of the harness

- It cannot block WebView-level background requests the page makes outside `fetch`/XMLHttpRequest (for example image or script tags pointing at EPA). The product makes none; the harness blocks EPA navigations and `fetch`/XHR only.
- The injected script reads the page; it does not read the DOM of cross-origin frames. It reports `window.open` calls and `target` link clicks, but the exact way a WebView handles a `blob:` PDF is whatever the platform does after `onOpenWindow`.
- `target=_blank` / `window.open` handling differs between Android and iOS WebViews; the harness shows an explicit banner instead of choosing silently. "Load in this view" only works for same-origin URLs.
- `injectJavaScript`-based actions (IDB census, Clear data) need the page to be loaded and JavaScript enabled.
- HTTP over a LAN address is an insecure context: no service worker, no Cache API, no `crypto.subtle`; the product's verified download path fails there (observed on desktop Chrome, `reports/qa/full-audit/final-2026-12-02/remediation/device/lan_secure_context_probe.json`). A secure origin is required for scenarios 4 to 15.
- Remote debugging: iOS Safari Web Inspector needs a Mac; without one the harness Log and screenshots are the evidence. Android Chrome remote debugging needs USB and adb.
- Expo SDK 58 requires an Expo Go build that supports SDK 58. Whether the store version on a given phone does has not been checked.
- Expo Go over HTTP: whether each OS allows cleartext traffic in Expo Go on a given phone was not verified.
- No tunnel is configured or authorised. Do not run `expo start --tunnel` or any public tunnel for this project.

## Not verified at the time this harness was built (2026-12-02)

No physical Android phone or iPhone was operated by the builder. Nothing in this folder has run on a device. It compiled for Android and iOS (`npx expo export`), passed `expo-doctor` (20 of 20), passed its 6 Node tests, and its policy/injected-script logic was exercised in Node.
