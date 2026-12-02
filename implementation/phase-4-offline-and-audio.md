# Phase 4: Offline and Audio

**Objective:** earn the right to say "works without signal" (GATE-002) and to play audio (GATE-003).
**Spec tasks:** 4.1–4.7 · **Docs:** [13](../docs/13-offline-pwa-and-audio.md), [15 §6–8](../docs/15-testing-and-verification.md)

## Entry criteria
Phase 3 exit met.

## Steps
1. 4.1 Service worker (Workbox `injectManifest`), cache versioning, update banner.
2. 4.2 PackageStore: atomic save with hash verification, persistent storage request, quota handling.
3. 4.3 Offline search and staleness banner.
4. 4.4 **[HUMAN]** Device matrix:
   - ≥ 1 Android/Chrome and ≥ 1 iPhone/Safari (Home-Screen installed);
   - OFF-01…08 with screen recordings;
   - record results in docs/15 §6 and set GATE-002 in docs/20.
5. 4.5 Audio engine decision (DEC-003): check the TTS terms/licence first, then build MP3s for the release catalog's matched entries only.
6. 4.6 **[HUMAN: ES]** Listen to every asset; APPROVE or REJECT. Ship only APPROVED. Then add AudioService and play controls.
7. 4.7 Accessibility pass (A11Y-01…06).

## Exit criteria
- GATE-002 PASS with device evidence, **or** the offline claim is removed from all materials and the reason recorded.
- GATE-003 PASS, **or** audio is removed from the release.
- Size budgets reported (NFR-004).

## Known unknowns to resolve here
- iOS eviction behaviour.
- tesseract.js asset size and speed on the reference Android.
- Whether the CSP needs `'wasm-unsafe-eval'` for tesseract.js.
