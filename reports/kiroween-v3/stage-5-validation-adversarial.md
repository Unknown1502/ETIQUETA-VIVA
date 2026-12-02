# Protocol V3 — Stage 5: Validation and Adversarial Review

## Criteria matrix

| Criterion | C6 Etiqueta Viva | C2 Exhume | C3 Possessed |
|---|---|---|---|
| Real problem significance | **PASS**: poisoning burden (E16), federal law (E13) | PASS | PARTIAL |
| Evidence quality | **PASS**: federal survey (E15), EPA primary (E13, E14), 33-org docket comment (E17) | PARTIAL (volunteer report; no user-pain quotes) | PASS (Pew) |
| User specificity | **PASS** (handlers, workers, crew leaders) | PASS | PARTIAL |
| Differentiation | **PASS** (Stage 3) | PARTIAL | PARTIAL |
| Innovation | PASS: public datasets combined in a new way (matches rubric wording) | PARTIAL | PARTIAL |
| Technical depth | PASS (PDF segmentation, template matching, negation safety, offline) | PASS | PASS |
| Judge-visible impact | PASS | PARTIAL (needs a research audience) | PARTIAL |
| Design potential | PASS (low-literacy, offline, audio is a real design brief) | PARTIAL | PARTIAL |
| Integration feasibility | **PASS (tested)** | INSUFFICIENT EVIDENCE | PARTIAL |
| Demo reliability | PASS (offline cache) | PARTIAL | PARTIAL |
| Verification quality | **PASS** (EPA-published audit trail) | PASS | PASS |
| Official category fit | PARTIAL–PASS (Frankenstein; theme-tone risk) | PARTIAL (Resurrection is arguable) | PARTIAL |
| Meaningful Kiro usage | PASS (Crew App + Power + MCP + PBT + hooks are natural, not bolted on) | PASS | PARTIAL |
| Real user demand (product-level) | **INSUFFICIENT EVIDENCE**: demand for *access* is documented (E17); demand for *this tool* is not yet validated with any user organisation | INSUFFICIENT EVIDENCE | FAIL-leaning |

## Adversarial review: the Skeptic attacks C6

| Attack | Strongest version | Response | Survives? |
|---|---|---|---|
| "Not a real problem: workers don't read labels" | Workers rarely touch containers; WPS training is already required "in a manner the worker can understand" | **Handlers** do read labels and are a named user. Workers use the posting and REI sign, which the concept covers. The 33 organisations asked specifically for independent access via phone camera and QR on REI signs (E17) | Yes, but the handler/worker split must be explicit in the pitch |
| "Already solved" | PPLS Español tab; PNASH; registrants' QR codes; full compliance by 2030 | T5 shows the RUP labels I sampled had no Spanish discoverable as of today. PNASH has 40 labels. Old containers persist. Gap window is about 2026–2030 | Yes for the hackathon; **weak** as a long-term startup |
| "Differentiation is cosmetic" | "It's a translation app" | It does no machine translation. It is an official-phrase engine with an audit trail, plus offline use plus posting/REI workflow | Yes |
| "LLM wrapper" | — | The core is deterministic; an LLM is optional for segmentation only | Yes |
| "Real inputs?" | — | Real EPA labels, real Reg. Nos. | Yes |
| "Can the main claim be proven?" | Coverage may be too low to matter | That is exactly the Day-1 kill criterion (≥ 60%, 0 negation errors) | **Conditional** |
| "Hidden access dependency" | EPA rate limits or outages during judging | Static PWA plus pre-built cache; no runtime dependency | Yes |
| "Safety liability" | A wrong match ("induce vomiting") could hurt someone | Exact-match only; negation-aware property tests; English always shown beside the Spanish; "La etiqueta es la ley". Unmatched sentences are never translated | Yes, if enforced by tests |
| "Judges won't get it" | — | Single before/after; one-line stats | Yes |
| "Theme fit" | A serious worker-safety tool in a Halloween hackathon | Stage One only needs "reasonably fits the theme". Frankenstein's definition (a chimera of technologies) fits. Do **not** use Día de Muertos imagery | Yes, with tone discipline |
| "Coverage of Indigenous-language speakers" | 2% primary Indigenous (E15); advocates name Mixtec, Zapotec, Kanjobal | Out of scope; icons and audio help low literacy. State the limitation honestly | Partially; a stated limit |
| "Smartphone access" | Some workers lack smartphones or data | Offline PWA plus printable bilingual posting and QR cards (requested in E17) | Partially |

**Skeptic's best remaining objection:** product-level demand is unvalidated, and the core coverage number is unknown until Day 1. Both are converted into explicit gates rather than assumed away.

## C2 and C3 under attack (short)
- **C2:** "Discovery is already served; the 2025 wave is fading; DataLumos blocks automation; the topic may read as political." → survives only as a narrow integrity/reproduction tool. **Weak finalist.**
- **C3:** "Owners don't fix 21% of their own broken links. Who pays or cares?" → demand is not shown. **Eliminated** from finalists.

## Gate report — Stage 5
- **C6 survives**, conditional on (G1) Day-1 coverage ≥ 60% with 0 negation errors and (G2) at least one real user organisation confirming the use case before final submission.
- **C2 is kept as an alternate** (PARTIAL).
- **C3 is eliminated.**
