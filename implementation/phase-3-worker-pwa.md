# Phase 3: Worker PWA

**Objective:** the complete worker/handler journey online: number → confirm → product → version → sections → Spanish/English → source.
**Spec tasks:** 3.1–3.10 · **Docs:** [04](../docs/04-functional-requirements.md), [06](../docs/06-ux-and-interface-specification.md), [12 §3–4](../docs/12-api-contracts.md)

## Entry criteria
Phase 2 exit met, and packages exist in `app/public/data/`.

## Build order (each step shippable on its own)
1. 3.1 scaffold (CSP meta, i18n, router, limitations screen)
2. 3.2 manual entry → 3.3 catalog resolve → 3.4 product + version
3. 3.5 statement cards + RenderGuard
4. 3.6 source screen
5. 3.8 not-available screens
6. 3.9 camera/OCR. Last, because typed entry already covers the journey.
7. 3.7 Agricultural Use rendering. Blocked on the DEC-006 copy review. Until then the section shows the English + notice **without** the static line.
8. 3.10 E2E suite.

## Key implementation constraints
- Spanish content is read only from packages and checked by `RenderGuard` before display.
- No `dangerouslySetInnerHTML`. Text nodes only.
- `lang` attributes on every content node.
- Touch targets ≥ 56 px. First aid is one tap from the product screen.
- No network call to `*.epa.gov` (E2E-NET).

## Exit criteria
- E2E-01…14 pass in mobile emulation.
- Typed-entry journey to first aid in ≤ 3 interactions (NFR-001 count).
- The UI copy file is ready for the native-speaker review (NFR-013), with the reviewer recorded.
