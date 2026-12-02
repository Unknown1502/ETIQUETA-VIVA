# Kiroween 2026 — Protocol V3 — Stage 0: Competition Intelligence

Access date for every source below: **2026-11-25**. All official pages were fetched live (`maxAge: 0` or direct `curl`).
Tags: [VERIFIED FACT] = read in the primary source; [INTERPRETATION] = my reading; [HYPOTHESIS] = untested; [UNVERIFIED]; INSUFFICIENT EVIDENCE.

> Note on prior work: the v2 report folder that memory points to (`reports/kiroween-v2/`) is **no longer on disk** (workspace was empty on 2026-11-25). Nothing below depends on it. All claims here were re-read from source.

## Evidence ledger (Stage 0)

| ID | Source (URL) | Type | Publication date | Claim supported |
|---|---|---|---|---|
| S1 | https://kiroween.devpost.com/ | PRIMARY (official) | live page | Categories, bonus prizes, submission highlights, judges list, 19,314 participants, deadline Dec 4 2026 2:00 PM PT |
| S2 | https://kiroween.devpost.com/rules | PRIMARY (official rules) | "Updated November 16, 2026" | Dates, eligibility, project and submission requirements, judging stages, criteria + weights, tie-break, prize table |
| S3 | https://kiroween.devpost.com/resources | PRIMARY | live page | 4,000 credits, ID check via Didit, credit request deadline Dec 1 12:00 PM PT, redeem by Dec 4 |
| S4 | https://kiroween.devpost.com/details/faqs | PRIMARY | live page | One category per project; /.kiro must be at repo root; working URL required |
| S5 | https://kiroween.devpost.com/updates/47909-meet-the-kiroween-judges | PRIMARY (official update) | "2 days ago" (~2026-11-23) | Judges' own stated preferences (quotes below) |
| S6 | https://kiroween.devpost.com/updates | PRIMARY | live page | Australia + Indonesia added; build session = "Flappy Kiro" spec-driven demo |
| S7 | https://kiroween.devpost.com/project-gallery | PRIMARY | live page | "The hackathon managers haven't published this gallery yet" → 2026 submissions not visible |
| S8 | https://kiroween-2025.devpost.com/project-gallery (HTML `winners-json-ld` block) | PRIMARY (Devpost structured data) | 2025 edition | Full 2025 winner list with prize names |
| S9 | https://kiroween-2025.devpost.com/rules | PRIMARY | 2025 edition | 2025 criteria were 3 (Potential Value, Implementation, Quality & Design), not 5 |
| S10 | https://kiro.dev/docs | PRIMARY (vendor docs) | "Page updated: November 20, 2026" | Surfaces: IDE, VS Code ext, CLI, Web, Mobile, Crew; features list |
| S11 | https://kiro.dev/docs/crew/ | PRIMARY (vendor docs) | "October 20, 2026" | Crew = open-source personal agent; scheduling, heartbeats, memory, channels (Slack, Discord, Telegram, Teams, Webex, WeCom, WeChat) |
| S12 | https://kiro.dev/docs/crew/apps/ | PRIMARY (vendor docs) | live page | Crew **App Kit**: an app contributes agents, skills, MCP servers, cron jobs, dashboard UI pages, side-panel tabs, backend processes; App Store via registry |
| S13 | https://kiro.dev/docs/powers/ | PRIMARY (vendor docs) | "November 12, 2026" | Power = `plugin.json` + `skills/` + optional `mcp.json`; user-authored, shareable from GitHub |
| S14 | https://kiro.dev/docs/hooks/ and /hooks/types/ | PRIMARY (vendor docs) | "November 15, 2026" | Hook actions: `command`, `agent`; 17 trigger types incl. Pre/Post Tool Use, File Save, Pre/Post Task Execution, Subagent Stop |
| S15 | https://kiro.dev/docs/cli/ | PRIMARY (vendor docs) | "November 3, 2026" | Headless runs in CI with API-key auth; custom agents; cloud sessions; ACP |

## 1. Exact category definitions [VERIFIED FACT — S2 §4]

| Category | Official text |
|---|---|
| Resurrection | "Bring your favorite dead technology back to life. Reimagine obsolete tech with today's innovations or solving tomorrow's problems." |
| Frankenstein | "Stitch together a chimera of technologies into one app. Bring together seemingly incompatible elements to build something unexpectedly powerful." |
| Skeleton Crew | "Build a skeleton code template lean enough to be clear but flexible enough to support various use cases. Show us its versatility with two distinct applications from your foundation." Repo must hold 2 separate folders for the 2 apps. |
| Costume Contest | "Build any app but show us a haunting user interface that's polished and unforgettable. Bring in spooky design elements that enhance your app's function." |

One project → one category (S4). An eligible project can win one Overall **or** one Category prize, plus any number of Bonus prizes (S2 §8).

## 2. Official judging criteria and weights [VERIFIED FACT — S2 §6]

- **Stage One (pass/fail):** "the Project reasonably fits the theme and reasonably applies the required tools featured in the Hackathon." Also: "Insufficient use of Kiro will result in disqualification at the Judges' sole discretion." (S2 §4)
- **Stage Two:** five criteria, equally weighted, **20% / 10 points each**:

| Criterion | Official question(s) |
|---|---|
| Potential Impact | Credible case for solving a real problem for a real audience? Does the solution address it *based on what's demonstrated*? Useful, intuitive, accessible? Would someone actually use this? |
| Technological Implementation | How thoroughly and skillfully does the project use **Kiro**? Thoughtful strategy to AI development? Variety of Kiro tools used impactfully? Deep understanding? Experimentation? |
| Design | Complete, coherent product experience, not just a technical PoC? Intuitive, polished, intentional? |
| Innovation/Idea | Creative and novel; differs from existing concepts? Unusual technologies or **public resources (like datasets)** leveraged or combined uniquely? |
| Presentation | Video shows project working **end-to-end**? Pitch says what problem, who for, why it matters? Easy to follow? Creative and memorable? |

- Judging methods may include "expert panels, peer review, automated AI-driven analysis, or any combination". Judges "are not required to test the Project and may choose to judge based solely on the text description, images, and video." (S2 §4, §6)
- Tie-break: re-score tied entries from scratch at 20 points per criterion, then +10 per round (S2 §6).
- Best Demo = highest Presentation score among the top 10% overall (S2 §6).

[INTERPRETATION] "Technological Implementation" scores **Kiro usage**, not the app's own engineering. Engineering depth shows up mainly through Design ("not just a technical PoC") and Potential Impact ("based on what's demonstrated").

## 3. Submission and eligibility requirements [VERIFIED FACT — S1, S2, S4]

| Requirement | Detail |
|---|---|
| Deadline | **Fri 2026-12-04 2:00 PM PT**; no extensions; no edits after the deadline |
| Newness | Built during Oct 30 – Dec 4, 2026; must disclose pre-existing code; Kiroween 2025 projects are not eligible |
| Team | Up to 3 people; one Representative submits |
| Excluded residence | Quebec, Argentina, Brazil, Italy, Philippines, Russia, Cuba, Iran, N. Korea, Syria, Belarus, Crimea, DNR, LNR, UAE, + OFAC-sanctioned countries |
| Repo | Public **GitHub** only; OSI license visible in About; **`/.kiro` at repo root, not git-ignored** (disqualification risk) |
| App | URL to a working app; test credentials go in the private submission field; must stay free to test until judging ends (Jan 29, 2027) |
| Video | Under 3 minutes, public YouTube, shows it running on its target device, no unlicensed music/trademarks |
| Kiro write-up | Required: IDE/CLI/Web/Crew, custom agents, hooks, specs, steering, MCP, PBT, powers (S2 lists these as examples) |
| Third-party APIs/data | "Entrant must be authorized to use them in accordance with any terms and conditions or licensing requirements" |
| Hardware | For non-phone/tablet/desktop hardware, sponsor may demand physical access |
| Credits | 4,000 credits; ID check (selfie + govt ID, via Didit); request by **Tue 2026-12-01 12:00 PM PT**; allow 48 business hours; Thanksgiving slowdown flagged (S5) |

## 4. Technical requirements [VERIFIED FACT]
- Must use Kiro (IDE, CLI, Web and/or Crew). The FAQ lists "vibe coding, agent hooks, steering docs, MCP, or specs" as qualifying usage (S4).
- No required cloud provider or API. No sponsor API that must be integrated at runtime. [VERIFIED FACT — absence confirmed in S1/S2]

## 5. Sponsor technology capabilities (Kiro, as of Nov 2026) [VERIFIED FACT — S10–S15]

| Capability | What it is (docs) | Hackathon-relevant use |
|---|---|---|
| Specs (+ bugfix specs) | Requirements → design → tasks | Core build discipline; the write-up asks how specs were structured |
| Property-based testing | Named in the rules' Kiro write-up list | Fits any project with a correctness claim (parsers, matchers, converters) |
| Hooks | 17 trigger types; actions `command` or `agent`; file and task triggers in IDE + CLI V3 | Validation gates such as "on File Save run the oracle suite" |
| Steering | `always` / `auto` / `fileMatch` / `manual` modes | Domain rules (e.g. legal/regulatory constraints) |
| MCP | External tools/APIs | Wrap the project's own data source as an MCP server |
| Powers | `plugin.json` + `skills/` + `mcp.json`; on-demand activation; shareable via GitHub | Ship the project's domain expertise as an installable power |
| Custom agents / sub-agents | Specialized agents, parallel sub-agents | Builder-side workflow |
| CLI headless | Non-interactive runs in CI with API-key auth | CI gate that runs agents on PRs |
| Web | Browser agent, multi-repo, opens PRs, autonomous mode, schedule | Background maintenance tasks |
| **Crew + App Kit** | Open-source personal agent; scheduling, heartbeats, memory; Slack/Discord/Telegram/Teams/WeChat channels. **Apps** bundle agents, skills, MCP servers, cron jobs, dashboard UI pages, backend processes | The only surface where the *product itself* can run on Kiro tech for end users; separate Best Kiro Crew App bonus ($1,000; judged among the top 50 that link a Crew app) |

## 6. Genuine Kiro-use opportunities [INTERPRETATION]
1. **Product-level:** a Crew App, so the deliverable runs on Kiro at runtime (scheduled monitors, channel alerts, dashboard page). This is the strongest "deep understanding" signal available and qualifies for an extra bonus prize. Risk: judges must install Crew to test it, so a web front end is still needed for the "working app URL".
2. **Power-level:** package the project's domain knowledge and MCP tools as a Kiro Power that others can install. Judges can see it, and it is reusable.
3. **Build-level:** specs with PBT on the core correctness claim; hooks that run the independent oracle on every save or task completion; steering for domain rules. This fits naturally only if the project *has* a hard correctness claim.

## 7. Previous winners (Kiroween 2025) [VERIFIED FACT — S8; summaries partly from project pages]

| Prize | Project | One-line description (from Devpost) |
|---|---|---|
| 1st overall | InteractionKit | Template for gesture-controlled games/apps (MediaPipe, Python) with demo apps |
| 2nd overall | UnitSet | "Frankenstein of UI creation": canvas + AI + code + live sandboxes |
| 3rd overall | SpookBnB | Vacation-rental site; dark mode turns it into a flashlight horror escape room |
| Best Resurrection (+ Influencer Judges' Choice) | Faxi | Fax ↔ internet bridge for offline seniors in Japan; handwritten fax → AI → email, bookings, orders → fax reply |
| Best Frankenstein | rumorNet | Misinformation detection across 100+ languages |
| Best Skeleton Crew (+ Most Creative) | Impulse Kit | "Tap the good, ignore the bad, learn fast" |
| Best Costume Contest | Seance | "Explore the world's darkest legends" |
| Best Startup | Splat-n-Treat WorldNotes | Spatial CMS on Gaussian splats |
| Influencer Judges' Choice | BlueKai | BlueSky client for KaiOS flip phones ("next billion users") |

Caveats:
- 2025 used **three** criteria (Potential Value, Implementation, Quality & Design; S9). 2026 adds separate **Potential Impact** and **Presentation**. 2025 winners are therefore only a weak guide to 2026 scoring. [VERIFIED FACT + INTERPRETATION]
- 2025 had 4,956 participants and 747 gallery projects (S8). 2026 shows 19,314 registrants (S1): about 3.9× the registrations. [VERIFIED FACT] Submission count is unknown. INSUFFICIENT EVIDENCE.
- Pattern [INTERPRETATION]: the two winners tied to a real problem (Faxi, BlueKai) both used **obsolete hardware as a live bridge for excluded people** and demoed a physical artifact working. The overall top 3 were template, UI-builder and playful-UX projects. Judges have **already seen a fax-for-seniors bridge**, so a near-repeat carries a novelty penalty.

## 8. Likely crowded lanes [INTERPRETATION — directional only, from 747 Kiroween 2025 gallery titles on page 1 plus winner list; 2026 gallery unpublished]
- Spooky-themed games and portfolios; "AI generates X" (books, courses, games); developer-tool templates; legacy-code migration ("Strangler Studio", "Legacy Resurrection Studio", "Protocol Resurrection Machine", "Necro-OS" variants); AI chat assistants.
- Sparse in 2025 winners and visible titles: products where an **independent external system confirms the result** (a receipt, an official record, a validator). This sparseness is *not* evidence of demand. It is only a gap in what was submitted.

## 9. Judges' stated preferences [VERIFIED FACT — S5, verbatim]
- Geethanjali Jayakumar Uma (AWS): "Bring me something wickedly creative that actually works. Show me how you used specs, steering and hooks to get there, not just the final result. Bonus points if Kiro surprised you along the way."
- Sergio Rodriguez Inclan: "Great projects don't need to be overcomplicated, I love seeing simple, focused solutions that tackle a real problem. A clean interface and an intuitive user experience…"
- Dustin Ellis: "…particularly paying attention to … technological implementation and presentation … demonstrating a breadth of knowledge across the Kiro surfaces and capabilities … a strong demo video that articulates the problem, and a functioning solution that solves the problem."

I have not inferred any sponsor preference beyond these quotes and the rubric.

## Gate report — Stage 0

| Check | Result |
|---|---|
| Official overview, rules, resources, FAQ, updates read | PASS |
| Criteria and weights taken from the rules, not from summaries | PASS (5 × 20%) |
| Previous winners from a primary source | PASS (Devpost structured data) |
| 2026 competitor submissions visible | INSUFFICIENT EVIDENCE (gallery unpublished) |
| Kiro capabilities current (docs dated Oct–Nov 2026) | PASS |

**Decision:** proceed to Stage 1. Constraints carried forward:
1. The rubric rewards a **demonstrated** real-problem solution plus **visible, varied Kiro usage**.
2. A Crew App or Power gives runtime-level Kiro usage.
3. A Faxi-like "obsolete bridge for seniors" concept has a novelty penalty.
4. Credits require an ID check by Dec 1, 12:00 PM PT.
