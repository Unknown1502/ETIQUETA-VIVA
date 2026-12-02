# 06 — UX and Interface Specification

Related: [03 journeys](03-user-personas-and-user-journeys.md) · [04 FR](04-functional-requirements.md) · [05 NFR-005](05-non-functional-requirements.md)

## 1. Design principles
1. **Calm and trustworthy.** Neutral palette, no horror or Halloween styling on safety content (DEC-019). The Frankenstein narrative lives in the pitch and the About screen, not in the warnings.
2. **Spanish first, English always reachable** (SAFE-002).
3. **Never imply completeness**: coverage counts on every product (FR-013).
4. **Big targets, few steps**: ≥ 56 px targets; ≤ 3 interactions to safety content (NFR-001/005).
5. **Icons always carry text**. No icon-only buttons.
6. **No colour-only meaning**. Matched and unmatched differ by label text and border style, not only by colour.

## 2. Information architecture
```
Inicio
├── Escanear (camera) → Confirmar número → [Transferencia] → Elegir versión → Producto
├── Escribir número → Confirmar número → …
├── Mis productos (offline list) → Producto
├── Buscar (offline catalog search) → Producto
├── Para empleadores (Phase 5): Hoja de referencia · Tarjeta QR · Lista para el equipo
└── Acerca de / Límites (FR-020)
Producto
├── Encabezado de identidad (FR-004 fields, label version, coverage, staleness)
├── Secciones (FR-006) → Lista de frases → Fuente (FR-009)
└── Guardar / Eliminar (FR-011)
```

## 3. Screen inventory
| ID | Screen | Req |
|---|---|---|
| SCR-01 | Inicio | — |
| SCR-02 | Permiso de cámara (explanation) | FR-002 AC1 |
| SCR-03 | Cámara | FR-002 |
| SCR-04 | Confirmar número | FR-003 |
| SCR-05 | Escribir número | FR-001 |
| SCR-06 | Transferencia / varios productos | FR-004 AC2/AC3 |
| SCR-07 | Elegir versión de etiqueta | FR-005 |
| SCR-08 | Producto | FR-004/006/013/021 |
| SCR-09 | Sección (statement list) | FR-007/008/010 |
| SCR-10 | Fuente (audit) | FR-009 |
| SCR-11 | Mis productos | FR-011 |
| SCR-12 | Buscar | FR-012 |
| SCR-13 | No disponible | FR-014 |
| SCR-14 | Acerca de / Límites | FR-020 |
| SCR-15…17 | Empleador: hoja, tarjeta QR, lista (Phase 5) | FR-015/016/017 |

## 4. Text wireframes

### SCR-08 Producto
```
┌──────────────────────────────────────┐
│ ◀ Atrás                  ● Sin señal │  offline badge (text + icon)
│ Lannate® LV INSECTICIDE              │  product name (24px bold)
│ Reg. EPA: 61842-55                   │  separate field
│ Antes: 352-384 (transferido 2023)    │  only if transferred
│ Empresa: …   Estado: Activo          │
│ PELIGRO  ·  Uso restringido          │  signal word chip (text, not colour only)
│ Etiqueta del 29 jul 2025 (archivo …) │  SAFE-005
│ ┌──────────────────────────────────┐ │
│ │ 38 de 52 frases tienen traducción│ │  FR-013 (example numbers)
│ │ oficial de la guía de la EPA.    │ │
│ └──────────────────────────────────┘ │
│ [ ✚ Primeros auxilios           ▶ ] │  56px rows, first aid first
│ [ 🧤 Equipo de protección        ▶ ] │
│ [ ⚠ Precauciones                 ▶ ] │
│ [ 🌿 Peligros ambientales        ▶ ] │
│ [ 🗄 Almacenamiento y desecho    ▶ ] │
│ [ ⏱ Reingreso (sin traducción)   ▶ ] │  FR-018
│ Guardado en el teléfono ✓ 20 nov     │  FR-011/021
└──────────────────────────────────────┘
```

### SCR-09 Sección: statement cards
```
┌ MATCHED card (solid border) ─────────┐
│ Si se ingiere: Llame inmediatamente  │  ES 22px, lang="es"
│ a un centro de control de …          │
│ ─────────────────────────────────    │
│ EN: If swallowed: Immediately call…  │  16px, lang="en"
│ [▶ Escuchar]          [Fuente ›]     │
└──────────────────────────────────────┘
┌ UNMATCHED card (dashed border) ──────┐
│ Sin traducción oficial disponible en │  notice (exact text)
│ esta guía.                           │
│ EN: Contains Paraquat, a Bipyridyl…  │  English shown at 20px
│                        [Fuente ›]    │
└──────────────────────────────────────┘
┌ PPE group ───────────────────────────┐  SAFE-008
│ Header statement (matched or not)    │
│   • item 1 (card)                    │
│   • item 2 (card)                    │
└──────────────────────────────────────┘
```

### SCR-10 Fuente
```
Etiqueta: 061842-00055-20250729.pdf · aceptada 29 jul 2025 · pág. 2
Texto en inglés de la etiqueta: "Remove and wash contaminated clothing before reuse."
Guía EPA (2.ª ed., dic 2024) · sección 6.6.x · pág. NN · entrada STGPL2-…
Guía EN: "Remove and wash contaminated clothing before reuse."
Guía ES: "<verbatim Spanish string of the matched guide entry>"   ← never hand-write Spanish here
Tipo de coincidencia: exacta · Motor v1.0.0
```

### SCR-04 Confirmar número
```
¿Es este el número de registro EPA?
 ┌───────────────┐  [image crop]
 │  352-384      │  (Usar este número)   56px
 └───────────────┘
 ┌───────────────┐
 │  352-3841     │  (Usar este número)
 └───────────────┘
 [ Escribir otro número ]
```

## 5. Components
| Component | Spec |
|---|---|
| `StatementCard` | Props: statement (from package). Variants are MATCHED or UNMATCHED or UNPARSED, selected by `status` only. Renders ES/EN per FR-007/008. Children: `AudioButton`, `SourceLink` |
| `IdentityHeader` | Renders the FR-004 fields; never concatenates the Reg. No. into the product name |
| `CoverageBanner` | `matched`, `total`. Text per FR-013 |
| `OfflineBadge` | `navigator.onLine` + last fetch failure; text "Sin señal" / "Con señal" |
| `StalenessBanner` | FR-021 |
| `AudioButton` | Hidden unless the asset is verified (FR-010) |
| `BigButton` | ≥ 56 px height, icon + text, full width on mobile |

## 6. Interaction details
- No swipe-only actions. Back is always a visible button.
- Long statements wrap; never truncate safety text. Pages scroll.
- Audio stops when the user leaves the screen.
- Camera: a tap captures (no auto-capture loop on low-end devices). Torch toggle if supported.

## 7. Accessibility (NFR-005)
- Correct `lang` attributes for TTS and screen readers.
- Focus order follows the visual order.
- Reduced-motion respected.
- Contrast tokens: text `#111` on `#FFF`; matched border `#1B5E20` with label text; unmatched dashed `#5D4037` with notice text; signal chips use text plus colour.

## 8. Error and empty states (exact copy, to be reviewed under NFR-013)
| State | Copy |
|---|---|
| Invalid number | "Número no válido. Ejemplo: 352-384" |
| Not in catalog | "Este producto todavía no está en Etiqueta Viva. Consulte la etiqueta o a su supervisor." |
| Not saved, offline | "Este producto no está guardado en el teléfono. Descárguelo cuando tenga señal." |
| Corrupt package | "Este paquete está dañado. Vuelva a descargarlo." |
| No saved products | "Todavía no tiene productos guardados." |
| Camera denied | "Sin cámara. Puede escribir el número." |

## 9. Language presentation rules
- Spanish guide text is rendered **verbatim**: no case changes, no added punctuation, no abbreviation.
- UI chrome is plain Spanish with short sentences.
- The notice text is fixed: "Sin traducción oficial disponible en esta guía." It is shown unchanged in every UI language, including English mode, and is never translated or paraphrased.
- The reason a statement has no Spanish is a separate status chip next to the notice (DEC-024): `PENDING_HUMAN_REVIEW` for `PENDING_REVIEW`, and `OCR_REQUIRED` for a page listed as unreadable (also shown in the unreadable-pages banner). `NOT_IN_SOURCE` is shown only for confirmed source absence, which no package records today. Generic `UNAVAILABLE`, `AMBIGUOUS`, `REJECTED` and `STALE_VERSION` show the notice with no chip, and their canonical status stays visible in "Fuente y evidencia". The chip text comes from `app/src/i18n/*.json`, and the Spanish chip wording is pending native-speaker review (NFR-013).
- With no verified catalog on the device (a first launch without a connection), home and product links show "catalog not on this device yet". They never say a product is missing from the catalog.
- Path A source wording: "Spanish text in EPA-accepted labeling (association confirmed by a person)". Never "official translation" or "EPA-approved".
- English source shows verbatim label text (normalized whitespace only).
