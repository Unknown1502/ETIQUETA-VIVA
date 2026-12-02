# 12 — API Contracts

Related: [07](07-system-architecture.md) · [08](08-data-sources-and-ingestion.md) · [11](11-domain-data-models.md)

There is **no runtime application server** in the MVP (DEC-010). "APIs" here are:
1. the external EPA contract;
2. the pipeline CLI;
3. the static HTTP data contract the PWA consumes;
4. the in-app TypeScript service interfaces;
5. the MCP tool contracts (developer tooling).

No authentication exists anywhere; none is needed.

## 1. External: EPA PPLS (observed; re-validate per [08 §2](08-data-sources-and-ingestion.md))
| | |
|---|---|
| Method / path | `GET https://ordspub.epa.gov/ords/pesticides/cswu/ppls/{regno}` |
| Input | `regno` normalized `C-P` (or `C-P-D`) |
| Output | `200 application/json` `{"items":[…]}` |
| Errors handled | timeout, 429, 5xx → retry (DATA-007); empty `items` → `NOT_FOUND`; schema violation → `SCHEMA_DRIFT_ERROR` |
| Example | `GET …/ppls/352-384` → one item with `"eparegno":"61842-55"`, `"productname":"Lannate® LV INSECTICIDE"`, `"product_status":"Active"`, `"signal_word":"Danger"`, `"rup_yn":"Yes"`, 29 `pdffiles` (observed 2026-11-26, V8) |

`GET https://www3.epa.gov/pesticides/chem_search/ppls/{pdffile}` → `200 application/pdf`. `pdffile` comes from the response above only.

## 2. Pipeline CLI (`ev`; Python entry point `ev_pipeline.cli`)
Exit codes for every command:

| Code | Meaning |
|---|---|
| 0 | OK |
| 2 | Usage error |
| 3 | Network failure after retries |
| 4 | Schema drift error |
| 5 | Parse failure |
| 6 | Safety validator failure |
| 7 | Gate failed (benchmark decision `NO_GO`) |

| Command | Input | Output | Notes |
|---|---|---|---|
| `ev ppls fetch --reg 352-384 --snapshot DIR` | Reg. No. | `DIR/ppls/{productId}.json` (raw) + manifest entry | DATA-001/004/007 |
| `ev labels fetch --product 61842-55 --file 061842-00055-20250729 --snapshot DIR` | IDs from fetch | `DIR/labels/{pdffile}` + sha256 | DATA-002; refuses files not listed in the raw JSON |
| `ev guide build --pdf PATH --out data/guide/STGPL-2e-2024-12/` | STGPL PDF | `entries.json`, `templates.json`, `verification.json` (statuses), `ingest-report.md` | DATA-005 |
| `ev guide verify --entry STGPL2-6.5.1-002 --status VERIFIED --role reviewer-a` | entry | updates `verification.json` | DATA-006, human action only |
| `ev segment --pdf PATH --out OUT.json` | label PDF | statements JSON (`statement.v1[]`) | DATA-009/010/011 |
| `ev match --statements IN.json --guide DIR --out OUT.json` | statements + corpus | `match-result.v1[]` | DATA-012; pure function wrapper |
| `ev package --snapshot DIR --product P --file F --out data/products/` | all of the above | `product-package.v1` + catalog update | DATA-013; runs validators; exit 6 on any SAFE breach |
| `ev audio build --guide DIR --out audio/ --engine <DEC-003>` | verified entries | MP3 + `audio-manifest.json` | DATA-014 |
| `ev bench g1 --corpus benchmark/g1/corpus --gold benchmark/g1/gold --out benchmark/g1/results` | corpus + gold | `g1-results.json` + `g1-report.md` | GATE-001; exit 7 on NO_GO |
| `ev refresh --catalog data/catalog.json` | catalog | `refresh-report.json` | DATA-015 |

## 3. Static data contract (served from the same origin as the PWA)
| Method | Path | Output | Errors | Client validation |
|---|---|---|---|---|
| GET | `/data/catalog.json` | `catalog.v1` | 404 → app shows "Catálogo no disponible" | schema MAJOR = 1; `datasetVersion` present |
| GET | `/data/products/{productId}/{labelFileId}.json` | `product-package.v1` | 404 → FR-014 | `packageSha256` from the catalog equals SHA-256 of the bytes; internal `integrity.canonicalSha256` recomputed; MAJOR = 1 |
| GET | `/audio/{assetId}.mp3` | `audio/mpeg` | 404 → hide play (FR-010 AC3) | SHA-256 equals the package `audio[].sha256` |

Path parameter validation:
- `productId` `^\d{1,6}-\d{1,5}(-\d{1,6})?$`
- `labelFileId` `^\d{6}-\d{5}-\d{8}$`
- `assetId` `^[0-9a-f]{16}$`

## 4. In-app service interfaces (TypeScript)
```ts
type RegNo = string & { __brand: 'RegNo' };
interface RegNoService { normalize(input: string): RegNo | { error: 'INVALID' | 'SLN_UNSUPPORTED' }; }
interface OcrService { recognize(img: ImageBitmap): Promise<{ candidates: { value: RegNo; conf: number; anchored: boolean; crop?: Blob }[] }>; }
interface CatalogService {
  load(): Promise<CatalogIndex>;                                  // IndexedDB first, then network
  resolve(reg: RegNo): Promise<{ matches: CatalogProduct[]; aliasKind: 'CURRENT'|'PREVIOUS_TRANSFER'|'LABEL_FILE'|'DISTRIBUTOR' }>;
  search(q: string): Promise<CatalogProduct[]>;                   // offline
}
interface PackageStore {
  get(productId: string, labelFileId: string): Promise<ProductPackage | { error: 'NOT_SAVED' | 'INTEGRITY' }>;
  save(productId: string, labelFileId: string): Promise<{ ok: true } | { error: 'QUOTA' | 'NETWORK' | 'INTEGRITY' }>; // atomic
  remove(productId: string, labelFileId: string): Promise<void>;
  list(): Promise<SavedPackageSummary[]>;
}
interface RenderGuard { verify(result: MatchResult, pkg: ProductPackage): 'OK' | 'DOWNGRADE_TO_UNMATCHED'; } // SAFE-001 on device
interface AudioService { play(assetId: string): Promise<void>; stop(): void; isAvailable(assetId: string): Promise<boolean>; }
```

## 5. MCP tools (developer tooling; `.kiro/settings/mcp.json`, V5)
Server `ev-ppls` (stdio, Python):
| Tool | Input | Output | Errors |
|---|---|---|---|
| `ppls_get_product` | `{ regNo: string }` | normalized Product + alias kind + versions | `INVALID_REGNO`, `NOT_FOUND`, `UPSTREAM_ERROR` |
| `ppls_list_label_versions` | `{ regNo }` | `[{labelFileId, labelRegNo, acceptedDate}]` | same |

Server `ev-guide` (stdio, Python; reads the local corpus only):
| Tool | Input | Output |
|---|---|---|
| `guide_search` | `{ text: string, limit?: number }` | entries whose EN key contains the query key (for **developer exploration only**) |
| `guide_get_entry` | `{ entryId }` | GuideEntry |
| `match_dry_run` | `{ englishStatement: string, section?: string }` | MatchResult from the real engine (same code path) |

**Rule:** the MCP tools never return machine-generated Spanish; `match_dry_run` returns the engine's result verbatim.

## 6. Review service: access by role (internal service `ev_service`; D-07, D-08)
Roles: `admin`, `translator`, `approver`, `adjudicator`, `guide_reviewer`, `publisher`, `auditor`. A request without a session gets **401**; a session without an allowed role gets **403**.

**`admin` has no implicit authority (D-07, DEC-029).** It passes only the routes that name it. It runs the service (users, label upload and EPA ingestion, qualification records, assignments, source-candidate import) and reads labels, statements and the dashboard because those are needed to do that. It does **not** read submissions, official pairings, page images, guide entries, packages or exports, and it is not a reviewer, approver, adjudicator, guide reviewer, publisher or auditor. The `admin` role **cannot be combined** with any other role (create or update returns 422; an account stored that way is reduced to `admin` only at request time). An administrator cannot change their own roles or record a qualification for themselves.

Blind review is enforced on every response that can carry a submission, not only on `/api/submissions`: the statements view and its export, and the submit, decision and adjudicate responses all pass through one projection (`project_submission` in `domain.py`; §6.4).

Review actions need the role **and**, where the action is a review, an active qualification recorded by a different person whose matching role is still held (reviewer qualification for an approver decision, an official-pairing confirmation and a source-candidate review; translator qualification for submitting; adjudicator qualification for adjudicating). The person who makes an assignment cannot be its translator or reviewer.

### 6.1 Read routes (enforced by `READ_ROLES`; tests: `test_service_read_roles.py`, role by role)
| Route (GET) | Allowed roles | Why |
|---|---|---|
| `/api/labels` | admin, translator, approver, adjudicator, publisher, auditor | admin needs it to ingest and assign; a translator needs the statements; a publisher needs the label list to build |
| `/api/labels/{id}/statements` | admin, translator, approver, adjudicator, publisher, auditor, **each with a different response** (§6.4) | everyone gets the source English, status and any *published* Spanish; candidates, reasons, ids and approvals are reviewer-class data, and a human submission's candidate is shown only to the sessions that may see that submission |
| `/api/labels/{id}/official-pairs` | approver, adjudicator, auditor | printed Spanish of a bilingual label is reviewer material |
| `/api/labels/{id}/pages/{n}.png` | translator, approver, adjudicator, auditor; **reviewer roles only** (approver, adjudicator, auditor) when the label carries a restricted bilingual source packet | a page of a bilingual label shows printed Spanish |
| `/api/submissions` | translator (own submissions only), approver (submissions assigned to them), adjudicator (disagreements and adjudicated), auditor (all) | blind review (§6.4): before release an author sees their own translation but never the reviewer's alternative text, note, name or qualification, whatever other roles they hold |
| `/api/guide/entries` | guide_reviewer, auditor | |
| `/api/packages` | publisher, auditor | |
| `/api/dashboard` | admin, approver, adjudicator, publisher, guide_reviewer, auditor | queue, gate and audit-chain status are not translator material |
| `/api/export/labels/{id}/statements.json` | approver, adjudicator, publisher, auditor; the **same projection as the statements route** (§6.4) | an export must not widen what a role can read |
| `/api/users` | admin only | |
| `/api/audit`, `/api/export/audit.csv`, `/api/audit/records/{label}` | auditor | the last one is the RestrictedAuditProjection (DEC-036): every statement's worker source next to its internal source, all submissions, qualifications with their credential references and official confirmations; `admin` does not qualify; each read is audited (`AUDIT_RECORDS_READ`) |
| `/api/source-candidates/{label}`, `…/evidence…`, `…/pages/{n}.png` | approver, adjudicator, auditor | restricted reviewer packet |
| `/console`, `/console/console.js`, `/console/console.css`, `/healthz` | public | the console shell is static code with no data; `/healthz` returns a status string. Listed so the exception is explicit |

### 6.2 Privileged actions (tests: `test_service_authorization.py`, 18 actions by 7 roles plus anonymous)
| Action | Role required | Further condition |
|---|---|---|
| Create or update a user; ingest a label; EPA lookup and ingest; import source candidates | admin | cannot change own roles; `admin` never combined with another role |
| Record a qualification | admin | not for oneself; the holder must hold the matching role; a retired or revoked record is history and is never reactivated; the same credential reference is not recorded twice (409); a second active record of the same person and kind is refused (409). Reissue semantics: open, DEC-033 |
| Assign a translation | admin | the assigner is neither translator nor reviewer; both hold active qualifications recorded by someone else |
| Submit a translation | translator | the assigned translator only |
| Approve, reject or disagree | approver | the assigned reviewer only; not the author; active reviewer qualification |
| Adjudicate | adjudicator | active adjudicator qualification; not the author or the reviewer |
| Confirm an official pairing | approver | active reviewer qualification |
| Review or adjudicate a source candidate | approver / adjudicator | qualification; the second reviewer differs from the first; the adjudicator differs from both |
| Verify a Guide entry | guide_reviewer | **no qualification kind exists** (open, DEC-032) |
| Build or publish a package | publisher | package validation and the G1 gate |

### 6.3 Status of this table
The table is **proposed**, not approved governance. It applies least privilege where a restriction is unambiguous. Unresolved, for owner review: whether `admin` should also read submissions, page images or packages for oversight; (resolved by N1: translators no longer receive any candidate, because a candidate is reviewer-only); whether `/api/export/...statements.json` should be open to a publisher; whether reviewer identity may be shown to an author after release (§6.4 shows it after release and hides it before; the owner's instruction was not to expose it before the policy permits); a qualification revocation route and the issuer-validity rule; the guide-reviewer qualification and independence rule; the credential evidence format (DEC-032).

### 6.4 Response visibility (blind review; N1)
**Policy applied** (the approved parts are the owner's instructions of 2026-12-01 and the pipeline invariant that a candidate is reviewer-only, `records.py`; the rest is proposed with this table): a submission is **released** when an adjudication is recorded or it reached a final APPROVED or REJECTED decision. Before release:

- the **author** sees their own translation, and the state, but never the reviewer's alternative text, note, name, qualification or approvals; this holds whatever other roles the account holds (the author rule is applied first);
- only the **assigned reviewer**, an **adjudicator** (for a disagreement) and an **auditor** read review content;
- no other translator, publisher, unrelated approver or admin reads another person's pending translation or any review content;
- candidates (human submissions, official-label pairs, unverified Guide entries) appear only to approver, adjudicator and auditor sessions; translators, publishers and admin get the published fields only (source English, status, published Spanish, hashes, page, source);
- error bodies and the write responses carry nothing a session may not read.

After release the record's published provenance (author, reviewer, qualification ids, review note and any adjudicated alternative text) is part of the statement's published `source`, so every statements reader sees it. **Superseded by DEC-036 (decided 2026-12-02):** the worker-facing source is an explicit allowlist (document, version, page, hash, Guide entry) and carries no reviewer or author identity, qualification id, note, rejected alternative or adjudication; the statements view and export give roles without review access only that worker projection; the internal record (`internal` in a reviewer-class statements response) goes only to the assigned reviewer, an adjudicator for a dispute, an auditor, and (for an official-label confirmation) the reviewer class; the complete record is the auditor-only `/api/audit/records/{label}`. See `reports/qa/FINAL-REVIEW-VISIBILITY-MATRIX.md`.

The matrix below is generated from the running service (`reports/qa/final-auth-audit-probes/n1_visibility_matrix.py`); `T` = the translator's text, `R` = reviewer alternative text or note, `I` = reviewer identity, `-` = none.

| Viewer | Before release: submissions | Before release: statements and export | After release: submissions | After release: statements and export |
|---|---|---|---|---|
| anonymous | 401 | 401 | 401 | 401 |
| admin | 403 | published fields only (export 403) | 403 | published fields (worker source only; export 403) |
| translator, the author | `T` (never `R` or `I`) | published fields only (export 403) | `T,R,I` (the author's own submissions list, N1 release rule; open choice V1-V6) | published fields (worker source only; export 403) |
| translator, another author | not returned | published fields only (export 403) | not returned | published fields (worker source only; export 403) |
| approver, assigned | `T,I`; `R` once they have disagreed | `T`; `T,R,I` after a disagreement | `T,R,I` | `T,R,I` in `internal` (their own review) |
| approver, not assigned | not returned | candidate withheld | not returned | published fields (worker source only) |
| adjudicator | disagreements only: `T,R,I` | disagreements only: `T,R,I` | `T,R,I` | `T,R,I` |
| auditor | `T,R,I` | `T,R,I` | `T,R,I` | `T,R,I` |
| publisher | 403 | published fields only | 403 | published fields (worker source only) |
| guide_reviewer | 403 | 403 | 403 | 403 |
| stored admin+approver (fails closed to admin) | 403 | published fields only (export 403) | 403 | published fields (worker source only; export 403) |
| translator + adjudicator or auditor, viewing their own | `T` only | `T` only | `T,R,I` (own submissions list) | published fields (the internal record is not returned to an author) |

Other service behaviour: `POST /api/source-candidates/import-accepted` returns **404** when the candidates file is not on the server and **422** when it is not readable JSON; a `bbox` query value that is not four finite numbers returns **422**.
