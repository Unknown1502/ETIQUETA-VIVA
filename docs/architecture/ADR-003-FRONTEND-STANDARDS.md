# ADR-003: Worker frontend standards

- Status: **Accepted by product-owner directive**
- Date: 2026-11-27
- Decision owner: PO/ENG
- Supersedes: the temporary no-build plain-JavaScript implementation choice recorded only in `reports/implementation/REPOSITORY-AUDIT.md`
- Confirms: DEC-015

## Context

A tested plain-ES-module prototype exists under `app/`. It has useful regression tests for product confirmation, package integrity, offline storage decisions and Spanish render gating. It does not satisfy the project standard in steering: Vite, strict TypeScript, Preact, `idb`, JSON localization and a build step.

The repository has Node 22 and npm. Browser executables and Python Playwright are installed. The migration can therefore be incremental and verified rather than a big-bang rewrite.

## Decision

The production worker app uses:

- Vite;
- TypeScript with `strict: true`, `noUncheckedIndexedAccess` and no `any`;
- Preact functional components;
- `idb` for IndexedDB transactions;
- JSON resources at `app/src/i18n/{es,en}.json` for UI chrome;
- safety content only from validated packages;
- a `PackageStore` that verifies package/document hashes on every read;
- a `RenderGuard` that fails closed before creating Spanish content nodes;
- Vitest for unit/component tests and fast-check where property testing adds value;
- Playwright for actual browser workflows;
- a Vite PWA/service-worker build whose service worker precaches the application shell only (DEC-026). Product packages and label PDFs are saved to IndexedDB only through an explicit user download, after content-hash and SHA-256 checks. The build fails if the precache manifest contains anything under `data/**`.

The worker remains a static PWA. It never calls EPA and does not depend on the internal review service at runtime. The internal FastAPI/SQLite review service is a separate publishing tool and is not shipped to worker devices.

## Migration strategy

1. Keep the existing 67 Node regression tests green and archive their source modules as a temporary reference.
2. Add the Vite/Preact/TypeScript build and JSON i18n.
3. Port pure modules first: canonical JSON, status gate, registration normalization, identity confirmation and source rendering.
4. Port storage with `idb`, then service-worker/package sync.
5. Replace the DOM entry point with Preact screens one vertical journey at a time.
6. Add Vitest tests for every ported module and Playwright tests for search → confirm → download → read → source.
7. Remove production references to the plain-JS entry point only after parity tests pass.

No type errors may be hidden with `any`, disabled strictness or unchecked package assertions.

## Consequences

- A dependency install and build become required release steps.
- The temporary Node module tests remain regression evidence but do not prove the Preact UI.
- Physical device testing remains separate from desktop Playwright and is required for GATE-002.
