# 03 — User Personas and User Journeys

Related: [02](02-product-requirements-document.md) · [06 UX](06-ux-and-interface-specification.md) · [14 safety](14-safety-security-and-privacy.md)

> **Provenance warning.** These personas are **constructed** from E15 (NAWS literacy/language), E17 (advocates' stated needs) and regulation (V9, V10). **No interviews were conducted.** They must be replaced or corrected by real user input (DEC-002). Names are role labels, not invented people.

## Shared operating conditions (apply to all journeys)
| Condition | Source | Design consequence |
|---|---|---|
| No cell signal or WiFi in fields | E14 tip; E17 | Offline packages (FR-011); no runtime network dependency |
| Limited English reading; most read Spanish "well" (80% of non-English-primary) | E15 | Spanish-first UI; Spanish safety text at the largest size |
| Some low literacy in any language | E17 | Icons with text labels, audio (FR-010), short screens |
| Gloved or dirty hands, sunlight glare | [INTERPRETATION] of field work | Touch targets ≥ 56 px, high contrast, no small gestures, no long typing |
| Time pressure (about to mix/apply, or exposure just happened) | [INTERPRETATION] | First aid one tap from the product screen; ≤3 interactions to safety content |
| Not everyone owns a smartphone, or data | E17 ("do not have access to the internet or smartphones") | Printed reference sheet (FR-015); a crew leader's phone can serve a group |
| Fear of retaliation for seeking information | E17 | No accounts, no tracking, no data leaves the device (NFR-007) |

## P-HAN — Pesticide handler (PRIMARY)
**Who:** mixes, loads, applies; WPS requires them to follow label PPE and handling statements. Likely Spanish-dominant (E15).
**Needs:** for *this* container, in this order: signal word → PPE → first aid → precautions → storage/disposal.
**Device:** own Android smartphone [HYPOTHESIS], often without signal.

### Journey J-HAN-1: before mixing, no signal (happy path)
| Step | User action | System behaviour | Req |
|---|---|---|---|
| 1 | Opens the installed app (airplane mode) | App shell loads from cache; offline badge shown | FR-011, NFR-003 |
| 2 | Taps **Escanear** and points at the label | OCR finds "EPA Reg. No. 352-384" | FR-002 |
| 3 | Sees "¿Es este número? 352-384" with a large button | Confirmation required even with one candidate | FR-003, SAFE-004 |
| 4 | Confirms | Catalog: "352-384 was transferred → now 61842-55 · Lannate® LV INSECTICIDE"; the label versions on the device are listed with dates | FR-004, FR-005, SAFE-005 |
| 5 | Chooses the version whose date matches the container, or the default latest | Product screen: signal word, section list, coverage "38 de 52 frases con traducción oficial" (example format; real numbers come from G1) | FR-006, FR-013 |
| 6 | Opens **Equipo de protección** | Spanish statement large; English beneath; play button; matched items keep their header | FR-007, FR-010, SAFE-008 |
| 7 | Sees one sentence in English with the notice | "Sin traducción oficial disponible en esta guía." | FR-008 |
| 8 | Taps **Fuente** | Label page number, guide section/page, entry ID | FR-009 |

### J-HAN-2: OCR ambiguity
OCR returns `352-384` and `352-3841` → both shown, neither preselected; the user picks or types (FR-003). OCR returns nothing → "No encontramos el número. Escríbalo." with a numeric keypad (FR-001).

### J-HAN-3: product not on the phone
In the catalog but not downloaded and offline → "Este producto no está guardado en el teléfono. Descárguelo cuando tenga señal." (FR-014). Not in the catalog at all → "Este producto todavía no está en Etiqueta Viva. Consulte la etiqueta o a su supervisor." No guessing, no partial data.

## P-WRK — Field worker (secondary)
**Who:** works in treated areas after applications; relies on the WPS central posting (V10) and warning signs (V9); usually doesn't handle containers.
**Needs:** "what product was applied, what are its hazards, what do I do if exposed". **Not** re-entry timing from the app.
**Device:** may not own a smartphone or have data (E17).

### J-WRK-1: from the central posting
1. At the central posting, reads the Reg. No. (required content per V10) or scans a QR companion card posted **next to** it (FR-016, SAFE-014).
2. Same identification and confirmation steps as J-HAN-1 (FR-003/004).
3. Opens **Primeros auxilios**, taps play (FR-010).
4. If they look for re-entry information: the REI statement appears in English with the notice. A static explanation says the warning signs and the employer decide entry; the app never says "puede entrar" (FR-018, SAFE-013).

### J-WRK-2: no smartphone
Reads the employer's printed bilingual reference sheet (FR-015) at the posting area. The sheet carries the same notice for unmatched statements and the same source references.

## P-CRW — Crew leader (secondary)
**Who:** organises a crew; may have the only reliable phone and data.
**Journey J-CRW-1, preparing phones (FR-017):** with signal, selects the products planned for the week → generates a preload list (QR on screen) → workers scan it → their phones download those packages → each phone shows "Guardado ✓ (fecha)". Staleness is shown if the packages are old (FR-021).

## P-EMP — Farm employer / compliance owner (secondary)
**Who:** responsible for WPS display (V10) and signs (V9).
**Journey J-EMP-1 (FR-015/016):** chooses products → prints the bilingual reference sheet and a QR companion card → posts them **beside** the required posting. The app's print view carries "Material de apoyo — no reemplaza la etiqueta, la hoja de datos de seguridad ni los letreros obligatorios." (SAFE-014). The app never generates or alters the 170.409 warning sign.

## Unhappy paths common to all
| Situation | Behaviour | Req |
|---|---|---|
| Package hash mismatch | "Este paquete está dañado. Vuelva a descargarlo." Nothing shown | SAFE-016 |
| Package older than 30 days | Yellow banner with dates; content still shown | SAFE-015, FR-021 |
| Audio file missing or mismatched | Play button hidden for that statement; text unaffected | SAFE-017 |
| Device storage full | Download refused with sizes shown | FR-011 |
