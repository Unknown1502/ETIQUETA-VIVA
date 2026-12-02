# Device test results (copy this file per device and environment)

| Field | Value |
|---|---|
| Date / time | |
| Tester | |
| Environment id | A-EXPO / A-CHROME / A-PWA / I-EXPO / I-SAFARI / I-PWA |
| Device model | |
| OS version | |
| Browser or Expo Go version | |
| Physical device? | yes / no (an emulator or simulator is not a physical device and is reported as such) |
| URL tested | |
| `https:` or `http:` / `isSecureContext` (harness log `environment`) | |
| Product build (SHA-256 of `app/dist/index.html`) | |
| Network | Wi-Fi / mobile data / airplane mode |
| EPA reachable? | must be no |

| # | Scenario | Result (PASS / FAIL / BLOCKED / NOT TESTED / NOT APPLICABLE) | Screenshot file | Notes, failure details, console/network errors |
|---|---|---|---|---|
| 1 | Initial load | | | |
| 2 | Limitations gate | | | |
| 3 | Language switch | | | |
| 4 | Search Paraquat | | | |
| 5 | Identity confirmation | | | |
| 6 | Reader, 35 statements and exact notice | | | |
| 7 | No unapproved Spanish | | | |
| 8 | Evidence crops | | | |
| 9 | Derived PDF opens | | | |
| 10 | PDF scroll / page navigation / zoom / rotation (pages 1, 20, 40) | | | |
| 11 | IndexedDB persistence (census) | | | |
| 12 | Force-close and relaunch | | | |
| 13 | Offline access (airplane mode) | | | |
| 14 | Failed download | | | |
| 15 | Retry and Cancel | | | |
| 16 | Orientation | | | |
| 17 | Small-screen confirm button | | | |
| 18 | Back button / gestures | | | |
| C/D 1-5 | Service worker, install, installed-app offline, recovery (browsers and installed apps only) | | | |

## Defects found

| ID | Severity (P0-P3) | Environment | Reproduction steps | Expected | Actual | Evidence file |
|---|---|---|---|---|---|---|
| | | | | | | |

## Statements this sheet does not make

An Expo Go result is not a browser or PWA result. A PASS here does not mark GATE-002, installability or any gate PASS; those are owner decisions after browser/PWA airplane-mode evidence.
