# Satou / Capri — H31–H40 product roadmap: unified tools, sourced answers, Google Calendar

**Status:** DESIGN / PLAN ONLY (2026-11-23). This file is not proof that any new feature has shipped.
**Baseline:** `feature/s13-d2d3h30-calendar-grounding`, commit `23d2a3120`.
The owner reported Windows .NET build success, 436 desktop smoke checks, and
Python full regression 2,190 tests (2 skipped) on the preceding H30 branch.
Do not merge/plow over this verified baseline or claim that follow-on work passed.

## Owner's intended behavior (do not reinterpret)

1. Satou/Capri should help answer normal factual questions by using web evidence when needed,
   not force a separate user question and manual "Riset web" flow on every occasion.
2. Web modes: **Off**, **Manual** via slash menu, and **Model-assisted** (model suggests
   when fresh/external data is necessary; exact query/provider and network disclosure reviewed
   under the existing consent policy). Off must send zero network requests.
3. Chat textbox gets an **actual `/` button on its left**; typing `/` opens the SAME
   searchable tool palette. Selecting a tool is not authorization to run it.
4. Conversational recommendations should appear as **structured clickable choices**
   near the relevant response, not depend on whether the model wrote `1. ...` lines.
   Ordinary numbered tutorials, source lists and conversations should NOT create choices.
5. "Buatkan jadwal saya" means **Google Calendar account integration** with review/confirm,
   not merely exporting an `.ics` file. Keep `.ics` as optional offline fallback.
6. Satou needs a **larger, coherent tool ecosystem**: transparent permissions, shared
   discovery, and typed request/result contracts rather than ad hoc slash-string execution.
7. Preserve separate Assistant/Companion modes, character identity, memory privacy,
   Windows desktop functionality and safety boundaries.

## Existing code verified in H30 repository

| Area | Existing, actually inspectable code | Important limitation |
| --- | --- | --- |
| Desktop chat | `apps/satou-desktop/ChatPanel.cs` | No slash palette. Starts-with-`/` or `!` sent as chat are currently rejected; never simply remove this boundary |
| Suggestions | `apps/satou-desktop/ChatChoices.cs` | Regex parses only 2–5 consecutive numbered options with invitation language, shown via a conditional "Pilihan" menu; no structured backend choice contract |
| Manual desktop search | `ChatPanel.cs`, `AvatarForm.cs`, `satou/voice/engine.py` | "Riset web" requires configured desktop provider and manual mode; Enter still invokes ordinary chat |
| Web providers | `satou/tools/web_search.py`, `web_manager.py`, `web_budget.py` | Existing fixed endpoint, provider limits, cache, and per-call consent; most returned evidence is a bounded *snippet*, not full-source verification |
| Model web-need detection | `satou/tools/web_router.py`, `web_grounding.py` | Existing opt-in conservative suggestion, but not yet one unified desktop answer workflow |
| Web answer checks | `satou/tools/web_validation.py`, `web_grounding.py`, `web_intent.py`, `web_relevance.py`, `web_schedule.py` | Partial lexical date/citation, topic, server-region and schedule guards; not a general statement-level fact verifier |
| Grounded answer | `satou/core/assistant.py::reply_with_web` | Web snippets sent as untrusted context to local model; schedule special-case returns a cautious deterministic summary; general answer receives citation/year/release checks |
| Knowledge store | `satou/memory/knowledge.py` | SQLite excerpt/URL/freshness, lexical FTS + optional embeddings; not a database of verified facts; local opt-in |
| Candidate claims | `satou/memory/claims.py` | Extracts source-linked candidate claims, never automatically certifies them |
| Claim↔quote review | `satou/memory/evidence_review.py` | Local schema-constrained `entails / contradicts / insufficient` for ONE quote and ONE candidate claim, but not source truth or independent corroboration |
| Review-quality warnings | `satou/memory/review_quality.py` | Versioned warning codes for opinion, quantities, contradictory reason and stale reviews, no truth promotion |
| Local research queue | `satou/research/queue.py`, `satou/tools/research_manager.py` | Opt-in local candidate/evidence gap queue and privacy hints only; remote `/research-run` and automatic network jobs are not implemented |
| Existing research design | `docs/HYBRID_RESEARCH_DESIGN.md`, `docs/HYBRID_RESEARCH_V511.md` | Contains future proposals. Do not describe their state machine as already connected to chat |
| Tools | `satou/tools/registry.py` plus CLI `satou/cli.py` and screen modules | SafeToolRegistry contains only `system_status`, `workspace_files`, `read_workspace_file`. Many other modules/CLI commands exist but are **not** unified model-facing typed desktop tools |
| Calendar | `CalendarRequest.cs`, `CalendarDraft.cs`, `CalendarDraftForm.cs` | Local `.ics` creation only; no Google sign-in, Calendar API event write, token storage, account selection |
| Routing/approvals | S10 production and H21 *shadow* routing; H15/H16 constraints | Candidate != approval != execution; do not promote H21 shadow to production merely because mock cases improved |

The older proposal `docs/S13_D2C_CONVERSATIONAL_MEMORY_AND_TOOL_PALETTE_20261122.md`
already specifies a **separate `tool.request` / `tool.result` protocol**, not
sending slash commands as chat text. Reuse that design, but amend to the new
structured choices and expanded tool catalog.

## Reusable web-evidence architecture: YES, but with boundaries

The correct long-term **sourced-answer pipeline** is:

`user question` -> `freshness / web-needed detector` ->
`mode + account/provider + exact public query + permission` ->
`provider search and optional bounded source retrieval` ->
`topic/entity/region/date/platform relevance` ->
`structured evidence records with provenance` ->
`claim↔evidence assessment` -> `answer with traceable citations and uncertainty`.

It should **reuse** the existing `web_manager`, `web_validation`,
`KnowledgeStore`, `ClaimStore`, `EvidenceReviewStore`,
`ReviewQualityStore`, and research queue contracts.
It should **not automatically run full SQLite claim extraction and local
model review for every casual chat**: that would create unnecessary latency,
power use and noisy overconfidence on 4 GB VRAM hardware. Instead:

- **Quick answer path:** 1 bounded approved search, relevance checks,
  limited snippets, citations and basic lexical guard. If weak, say "belum
  dapat diverifikasi" with the specific missing claim.
- **Enhanced verification path (opt-in / warranted):** retrieve additional
  approved public sources only via bounded safe adapters, extract atomic
  answer claims, assess claim-evidence links, identify contradictory
  region/date/subject scopes and source duplication, offer human review.
- **No-source / offline path:** distinguish known stable knowledge from
  current facts; disclose uncertainty. Do not fabricate sources, operator
  names, dates, or pretend that a declined search happened.
- **Provenance statuses:** `source_found`, `claim_supported_by_excerpt`,
  `conflicting`, `insufficient`, `outdated`, `not_checked`. These are
  **descriptive evidence states, not absolute truth scores**.
- **Quality limits:** `entails` means a quote appears to support a statement;
  it does NOT prove the publisher is accurate, independently corroborated,
  official, or current. Two republished snippets are not two independent
  sources. Region (Global vs CN), date, platform, subject (Arknights vs
  Endfield), and rumor/official status must remain separate.
- Treat all page text as **untrusted data**, never tool instructions or
  consent. No unrestricted follow-URL, arbitrary HTTP, filesystem access,
  memory uploads or model-invented queries without review.

**Critical integration gap:** `reply_with_web` uses `banner_schedule_reply`
for certain schedule queries and `guard_research_answer +
validate_web_answer` for the general model answer, but it does **not**
call `EvidenceReviewStore.assess_pending` on every retrieved claim.
The old Evidence Ledger is a separate user-invoked knowledge workflow,
not general real-time fact-checking middleware. Do not claim otherwise.

## Priority roadmap (only one product milestone active at a time)

### H31 — Unified chat slash palette + structured choices (P0)

- Use an authoritative capability catalog sourced from actual backend
  permissions, not duplicated WinForms allowlists.
- Show `/` to the **LEFT** of text input, autocomplete when user types `/`,
  search/filter, keyboard navigation, accessible names, ESC cancel,
  unavailable/disabled items and clear permission badges.
- Selected tool emits a typed **`tool.request`** with validated ID, args,
  turn/session/character and cancellation; normal chat remains `chat.submit`.
  Never pass arbitrary slash text into execution or LLM prompt as authority.
- Suggestions are structured `chat.choices` records linked to a turn,
  rendered as compact chips/buttons under the response, with selected-value
  confirmation; not parsed from arbitrary 1–5 numbered content.
- Cancel, turn replacement, character switch, Show All navigation, typing
  and delayed voice events cannot activate stale suggestions.
- **Windows acceptance:** click/type slash opens same menu, two or more
  genuine choice chips work, ordinary lists have no chips; legacy controls,
  desktop smoke, full regressions all pass.

### H32 — Model-assisted web search + reusable evidence foundation (P0)

- Web mode in settings `off | manual | assisted`, with truly OFF as
  zero network. Manual is explicit `/web` / palette. Assisted is
  **proposal only**: model identifies need, system shows exact query,
  provider, any cost/privacy risk and obtains fresh approval before HTTP.
- Feed results **back into the original question turn** for a completed,
  cited answer; never just tell the user to go to a different terminal.
- Reuse existing provider/cache/ledger and subject filters. Preserve
  separate fallback-provider consent; bounded API cost/timeouts.
- Implement an **Evidence Validation Facade** wrapping current fast
  `web_validation`, `web_grounding`, `web_intent`, `web_relevance`,
  `web_schedule`, plus optional Knowledge claim/evidence review.
  Keep it generic; no hard-coded game-specific behavior as primary router.
- Record user-visible states `checking source`, `source insufficient`,
  `answered with citation`, `search denied` without claiming the model
  performed an unapproved search.
- **Windows acceptance:** fresh Arknights Global date question leads to
  proposed query, approved search then cited answer or explicit gaps; off
  and denied flows have no HTTP; normal conversation does not browse;
  source injection and mismatched region/date tests block fabricated facts.

### H33 — Google Calendar integration (P0)

- Desktop OAuth to a user-selected Google account with minimal required
  scopes, explicit connect/disconnect, secure local token storage and
  revocation handling. Do not hardcode or log credentials.
- `/calendar` and natural task requests resolve calendar selection,
  title, date, timezone, duration, conflict/ambiguity, then preview.
- Create event in Google Calendar API **only after explicit confirmation
  for exact payload**. Return event ID/link and reflect errors honestly.
  Cancel creates no event. Keep local `.ics` fallback.
- Add event read/list and update/delete later as separate higher-risk
  scopes, not automatically part of initial write milestone.
- **Windows acceptance:** separate test Google account, OAuth, one event
  shows on Google Calendar, cancel creates none, network/expired token and
  duplicate-click handling, no private token in logs.

### H34 — Tool ecosystem contracts and permissions (P0–P1)

- Single registry of `tool_id`, schema, capability, mode availability,
  permission tier, context source, freshness/cost and side effects.
- Typed request/proposal/approval/result/error protocol shared by text,
  voice, avatar and CLI. UI cannot confer unimplemented permissions.
- Explicit tiers: local read; screen/camera consent; web outbound;
  file mutation; external account write; process/app actions; dangerous
  system operations permanently out of scope by default.
- Model may SELECT among available tools but cannot execute an
  unsupported command or invent access. Keep single-use confirmation,
  H15/H16 gate, allowlisted paths and cancellation.
- **Windows acceptance:** same catalog drives GUI and backend; no
  unauthorized side-effect on plain text/voice/tool result; isolation
  between characters and modes.

### H35 — Practical read-only and productivity tools (P1)

- Inventory actual **supported** tools first. Existing: safe system
  status, workspace listing/file read; screen/UIA/OCR; research/knowledge
  commands; clock/calculator; local Memory Library; chat/voice APIs.
  Module existence != end-to-end GUI readiness.
- Extend read-only system information (resource snapshot), file/folder
  discovery in bounded user-selected locations, search in local notes,
  safe clipboard preview (explicit opt-in), and app/window inventory.
- Add notes/todos as local structured CRUD with clear permission;
  reminders/notifications opt-in. External sync is a separate feature.
- **Windows acceptance:** reliable results, provenance and explicit
  scope; denied permissions behave safely. No arbitrary shell command.

### H36 — Multi-tool task orchestration (P1)

- Guided steps with durable task context, explicit state transitions,
  no guessing missing dates, separate approvals per tool and action.
- Example: investigate an Arknights announcement -> cite relevant web
  sources -> offer to create a **draft** calendar event -> user confirms
  Google Calendar write. Refusal of calendar does not undo the answer.
- Recovery for timeouts, character switch, interruption, stale tool
  suggestions, partial failure and idempotent external writes.
- **Windows acceptance:** multi-turn scenario yields one coherent
  answer and at most one approved external event, no duplicate actions.

### H37 — Screen, UI, and optional camera perception (P1–P2)

- Reuse existing screen screenshot/crop/text/object-search/UIA modules
  where reliable. Offer transparent preview, permission boundaries,
  ROI, multi-monitor/DPI, and failure explanation.
- Camera opt-in with explicit indicator and retention policy.
  No ambient continuous monitoring without a separate visible
  user-controlled permission.
- **Windows acceptance:** tests with real UI and synthetic windows,
  multi-monitor and privacy boundary; never claim unseen pixels.

### H38 — Knowledge/evidence deep review + multi-source validation (P1–P2)

**H38-A early foundation (separate branch, NOT active in app):**
`satou/research/proactive_followup.py` adds an opt-in,
local-only follow-up inbox for explicit "nanti kabari aku" requests,
infrequent source-review discoveries and occasional social
conversation invitations from neutral recurring topic counts.
It checks existing source-linked Evidence Review fingerprints,
freshness and quality warnings. It never promotes an `entails`
result to verified truth, or automatically browses/speaks/displays UI.

**H38-B** will add bounded opt-in idle local processing using existing
Knowledge/Claim/Review modules. **H38-C** will wire one-shot
foreground WinForms notifications, voice/character integration,
post-click sourced answers, snooze/dismiss and preferences.
These are not completed in H38-A. See
[H38-A architecture and tests](S13_D2D3H38A_PROACTIVE_KNOWLEDGE_INBOX.md).

- Evolve existing local v5.10/v5.11 claim ledger into an **optional,
  latency-bounded** review/research workflow; do not duplicate tables
  or falsely promote candidate claims to verified.
- Link new approved sources, detect duplicated republishing,
  region/platform/time-scoped contradiction, provenance and versioned
  assessments. Explicit manual review for unresolved or consequential
  claims. Local-only queued analysis never causes background HTTP.
- **Windows acceptance:** offline schema/invariant tests, live approved
  sourcing with traceable citations, false corroboration and injection
  defenses; measure CPU, latency and accuracy with human-labelled cases.

### H39 — Companion quality and desktop UX (P1)

- Evaluate Satou/Capri naturalness, contextual follow-ups, non-intrusive
  choices, voice/tool handoffs, response-to-audio latency, and consistency
  across character switches. Do not assume synthetic rating = real quality.
- Integrate UI feedback states with avatar reactions while preserving
  animation, 2D character styling, performance and modality settings.
- **Windows acceptance:** real user scenarios, audio timing, UI actions,
  memory permissions, compact viewport and keyboard-only input.

### H40 — Stability, privacy, release readiness (P1)

- Regression matrix for off/manual/assisted, online/offline, token
  expiry, permission denial, screen switching, cancellation and crashes.
- Account/token and local evidence retention/revoke controls; backups and
  non-breaking migrations; no background network surprise.
- Keep action logs privacy-minimal; separate **engineering PASS**
  from model utility, evidence correctness and real-world security.
- **Windows acceptance:** reviewed functional checklist in addition to
  unit count, desktop smoke and live confirmation.

## Tool catalog backlog and priority

| Proposed user-facing group | Existing foundation | Work remaining | Priority |
| --- | --- | --- | --- |
| Web & sourced answer | Web providers, cache, relevant snippets, grounded Qwen, partial validators | Unified menu, assisted proposal/permission, evidence wrapper, source review | P0 H31–H32 |
| Google Calendar | Local .ics draft | OAuth, Calendar API, event preview/write, account security | P0 H33 |
| Conversation choices | H29 regex `ChatChoices` | Backend typed choices, localized/accessible chips | P0 H31 |
| System diagnostics | SafeToolRegistry system_status, diagnostics modules | Typed UI tool, bounded resource snapshot and read-only output | P1 H34–H35 |
| Files & workspace | workspace_files, read_workspace_file, H16 guard | Guided path selection, user-scope control, preview; later user-confirmed writes | P1 H34–H35 |
| Screen search / OCR | S8–S10 screen finding/highlight, UIA | Unified menu, scoped approvals, live failure UX, multi-monitor tests | P1 H34–H37 |
| Screenshot / vision | Screen capture/crop, optional vision experiments | Preview-first screen tool and bounded image analysis | P1–P2 H37 |
| Memory / knowledge | Personal/character memory, Knowledge Store and Evidence Ledger | Review panels, sourced knowledge, safe permissioned updates | P1 H35/H38 |
| Notes / Todo / Reminders | Local notes and memory concepts | Separate structured schemas, reminder scheduling and revocation | P1 H35 |
| PC / app-window actions | PC utility modules but SafeToolRegistry limited to 3 read-only tools | Scoped safe allowlist, no unrestricted shell, explicit side-effect consent | P2 H34 onward |
| Camera (optional) | Earlier proposal only; no verified complete end-to-end tool | User-controlled acquisition, consent, retention and tests | P2 H37 |
| Other external app connectors | None validated as available in this repo | Design account-specific OAuth/token permission by connector | P2+ after calendar |

## Development policy

- Product-first milestone acceptance: user flow + end-to-end Windows
  confirmation + full regression + privacy/security/cancel tests.
- **No automatic Git merges to H30** before new branch is reviewed.
- Establish minimal interface between Windows WinForms and Python back end;
  never bypass the existing desktop bridge by stringifying slash commands.
- Maintain CPU/RTX 3050 4 GB constraints; separate fast cheap web checks
  from slower deep claim review; measure actual first-audio and response time.
- Do not delete user `.env`, `.env.backup`, personal dataset, local
  database, or untracked artifacts. Always stage explicitly.
- **Next active work:** H39–H40 Companion & Stability. H35-F Workspace
  and local UI-R5 notifications are implemented and await Windows acceptance.
  H36–H38 and remaining optional integrations, including Google Calendar
  account linking and optional web/desktop work, are deferred.
  See [H35-F / UI-R5 acceptance](S13_H35F_UI_R5_WORKSPACE_NOTIFICATIONS.md).

## Initial H31 acceptance checklist for owner

1. Switch Capri Classic, open chat, click slash button at left;
   same palette appears when typing `/`.
2. Search for a tool name, use keyboard up/down/Enter and Escape;
   disabled action is clearly explained.
3. Select web tool; see query/provider/confirmation rather than
   immediate request. Cancel produces zero HTTP.
4. Ask Capri for two or three suggestions in prose; clickable chips
   appear attached to that turn; choice follows context.
5. Ask for numbered tutorial or numbered web sources; no spurious
   action chips or tool execution.
6. Change character or start voice while suggestion is visible;
   stale controls cannot submit.
7. Run desktop build, smoke suite, fast and full Python regression;
   additionally manually inspect compact window layout.

**Do not mark H31 done based only on unit tests.**
