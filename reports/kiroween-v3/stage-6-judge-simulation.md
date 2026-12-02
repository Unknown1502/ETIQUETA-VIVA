# Protocol V3 — Stage 6: Judge Simulation (estimates, not evidence)

Rubric: the official five criteria, 10 points each, equally weighted (Stage 0 §2). The scores below are **simulated judgment ranges**. They are not predictions of placement and not calibrated probabilities. Differences under 1 point are noise.

## C6 Etiqueta Viva, assuming the Day-1 gate passed and a polished build

| Criterion | Senior technical judge | Sponsor (Kiro) judge | Product/design/impact judge | Where they disagree |
|---|---|---|---|---|
| Potential Impact | 7–9: "real, specific, measurable" | 7–8 | 8–9: "a named population with numbers" | Technical judge asks whether handlers have phones in the field |
| Technological Implementation (Kiro) | 6–8 | 6–9: depends on whether the write-up shows hooks blocking unsafe output, PBT invariants, the Power and the Crew App actually working | 6–8 | **Biggest spread.** It is all execution and write-up; nothing here is guaranteed by the idea |
| Design | 6–8 | 6–7 | 5–8: "low-literacy offline UX is hard; a cluttered label dump would sink it" | Design judge is the most sceptical |
| Innovation/Idea | 7–8: "public datasets combined uniquely" (rubric wording) | 7–8 | 7–9 | Small spread |
| Presentation | 7–9: strong before/after, airplane-mode moment | 7–8 | 7–9 | — |

**What each judge would find novel:** using three federal artifacts that were never connected (label API, phrasebook, WPS posting) to produce official Spanish for any label, with refusal to machine-translate safety text.
**Technically impressive:** negation-safe exact/template matching over messy PDFs with an audit trail; offline packaging.
**Already exists:** PNASH (40 labels); PPLS Español tab; NPIC.
**Likely execution failure modes:** low coverage on real labels; cluttered UI; Kiro write-up that lists features without evidence.
**Memorable after 3 minutes:** "EPA's own Spanish instructions say *'link coming soon'*. Here's the link, offline, out loud."

## Real-user perspective (not a judge)
- **Handler at 6 a.m., no signal:** needs the PPE and first aid for *this* jug in Spanish, fast and large. C6 delivers that if the label is in the offline cache. If it isn't cached and there's no signal → failure. Mitigation: the crew leader pre-loads the farm's product list (Crew App/posting workflow).
- **Field worker:** cares about "can I go back in yet?" and "what do I do if I feel sick?" The REI is **not** in the EPA guide (T4). The concept must show the REI as hours or time remaining plus the federal bilingual sign text, and must avoid free translation.
- **Crew leader / employer:** wants WPS posting compliance with less paperwork. They would adopt this only if it saves time [HYPOTHESIS, unvalidated].

## C2 Exhume (alternate), short
Impact 5–7 (narrow audience), Kiro 6–8, Design 5–7, Innovation 6–7, Presentation 5–7. Disagreement: the product judge may see it as niche or political. Real user: a data librarian would use it only if it beats findlostdata plus manual checks.

## Gate report — Stage 6
- C6's simulated ranges are higher than C2's on Impact, Design potential and Presentation.
- C6's largest uncertainty is **Technological Implementation**. That score depends on execution and write-up, not on the idea.
- No calibrated win probability is claimed.
