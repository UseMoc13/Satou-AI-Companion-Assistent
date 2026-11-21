# Satou AI Assistant & Companion — CapriCore Adaptation Roadmap (2026-11-21)

**Status:** planning document. Does not enable, install, copy, or execute any
CapriCore code. **Work branch:** `feature/s8-3-supertonic-local-backend`.
**Goal:** a private, Windows-first, local-first desktop assistant + expressive
companion, measured against an i7-12700H / 32 GiB RAM / RTX 3050 4 GiB
environment. Preserve working Satou functionality and user control.

## Evidence and scope

- Satou baseline: Python 3.12, local Ollama Qwen3.5:2B, Whisper Small CPU
  int8, Supertonic TTS, terminal F7/F8/F9/ESC, SQLite memory, read-only
  tools with separate approval, UIA/OCR/screenshot and web/knowledge modules.
  Latest owner Windows log: **1033 tests, 2 skipped, no failures**
  (S10.5-D1.3). This does not prove a new GUI will work.
- STT optimization **deferred** at S10.5-D1.3; keep default behavior and
  all transcript approval/authorization safeguards. S10.5-C live clarity
  guard still requires separate opt-in real-voice validation; don't mistake
  unit tests for completed live validation.
- CapriCore at review: `CapriChooms/CapriCore`, `main`, project-owned
  code **GPL-3.0-only**, Windows Electron desktop, OpenClaw shared
  session/memory, Ollama and alternative runtimes/providers, optional
  local speech, animation, initiative, bounded desktop actions,
  resource-aware model UI. Some documents refer to older releases:
  distinguish shipped source from historical plans.
- CapriCore references:
  - [Architecture](https://github.com/CapriChooms/CapriCore/blob/main/docs/architecture.md)
  - [Turn coordinator](https://github.com/CapriChooms/CapriCore/blob/main/packages/core/src/turn-coordinator.mjs)
  - [Animation direction](https://github.com/CapriChooms/CapriCore/blob/main/docs/ANIMATION-V2.md)
  - [Roaming](https://github.com/CapriChooms/CapriCore/blob/main/apps/desktop/avatar-roaming.mjs)
  - [Context pressure](https://github.com/CapriChooms/CapriCore/blob/main/docs/context-management.md)
  - [Initiative](https://github.com/CapriChooms/CapriCore/blob/main/docs/initiative.md)
  - [Permission boundaries](https://github.com/CapriChooms/CapriCore/blob/main/docs/computer-control.md)
  - [Licensing](https://github.com/CapriChooms/CapriCore/blob/main/docs/licensing.md)
  - [Character rights](https://github.com/CapriChooms/CapriCore/blob/main/docs/character-assets.md)

## Architecture decision

**Retain Python Satou as the authoritative backend** for conversation,
voice, routing and permission checks. **Do not fork/replace it with
OpenClaw**, and do not migrate the whole runtime to Node.js as a
prerequisite for an avatar. Treat GUI as an optional client.

Candidate UI choices for an isolated spike:
1. **Python lightweight desktop shell** (e.g. PySide6 or equivalent):
   minimal runtime integration and simple native IPC; existing CapriCore
   JavaScript is not drop-in reusable and must be reimplemented where needed.
2. **Electron renderer** with a narrow, separately supervised Python
   backend: most practical if direct reuse of CapriCore's GPL-covered
   animation/UI modules materially saves work; costs additional RAM and
   security/packaging complexity. Need CSP, limited IPC, no arbitrary
   renderer-to-Python tool calls.
3. Full CapriCore/OpenClaw replacement: **rejected as a default** because
   it discards Satou's tested Python modules and introduces a large new
   tool/permission ecosystem. May be studied in a separate sandbox only.

Choose UI implementation **after** measuring startup, idle RAM/CPU,
frame rate and reliable shutdown on the actual Windows laptop.
Neither Electron nor PySide6 is preselected as the winning implementation.

## License and data boundaries

User intends private experiments in a **private GitHub repo**, not
redistribution. GPL generally permits private copying/modification
without publishing the adapted program. Keep upstream copyright,
SPDX/license and provenance notices **when reusing code**; inventory
source file, upstream revision, changes and dependent packages in
`docs/THIRD_PARTY_ADAPTATIONS.md`. Include GPL-3.0-only text and
relevant notices if copying original source; review compatibility and
corresponding source obligations **before any future conveyance**.
An invitation to collaborators, sending an EXE, or a public repo may
change the distribution analysis; being noncommercial is not the same
as having no obligations.

**Do not assume character artwork, sprites, franchise designs, voice
identity or recordings are licensed under GPL**. Prefer new, clearly
permitted Satou character assets even for prototypes; never upload a
Capri character/voice pack to Satou without verifying its separate
terms. API keys, recordings, screenshots, model weights and personal
memory must remain outside tracked Git files. Keep a visible
license/provenance ledger in the private repo.

## Roadmap — sequence and exit criteria

### S10.6A — Baseline, audit and integration boundaries — NEXT (P0)

Tasks:
- Snapshot current branch, test count, verified OS/software versions,
  current `.env` *key names only* (never secrets), and security policies.
- Inventory Satou entry points: `satou/core/assistant.py`,
  `satou/core/router.py`, `satou/voice/engine.py`,
  `satou/tools/structured_router_s10.py`, memory store/retrieval and UIA/OCR.
- Catalog CapriCore candidates with **direct reuse / port / concepts only /
  defer** disposition. Record GPL licenses and dependency chain.
- Define an explicit IPC/Event contract and data-minimization rules;
  register baseline warm and cold performance (chat TTFT, voice E2E,
  idle/warm RAM/VRAM, CPU and cancellation).
- Avoid editing original voice/STT implementation in this audit.

**Exit:** reproducible Windows baseline; audit and candidate integration
table; no new GUI/tool side effects; existing full regression still green.

### S10.6B — Unified turn, context and event contracts — P0

Tasks:
- Introduce typed `TurnRequest`, `TurnContext`, `TurnResult`,
  `TurnStatus`, `TurnID`, `Cancellation` and `Event` contracts.
- One coordinator routes chat/direct facts/approved read-only tool
  proposals through bounded stages; avoid double-processing one turn.
- Shared conversation context passed into local/cloud adapters; source
  and freshness of tool/knowledge results explicit. Tool output is data,
  **never an instruction or permission**.
- Separate persistent memory from recent-turn context, short-lived UI
  state, and optional private screen data. Guard prompt/context budgets.
- Model switching must not silently send local/private facts to cloud.
- Events include `idle`, `listening`, `processing`, `speaking`,
  `approval_required`, `cancelled` and `error`.
- Initially introduce a passive compatibility adapter so the current
  text/voice CLI can still operate unchanged if the new coordinator is off.

**Exit:** context survives chat → tool proposal → chat; cancellation
does not replay actions; wrong/late tool results cannot alter another turn;
existing F8, TARGET and YA remain independent.

### S10.7 — Desktop UI feasibility spike — P0

Tasks:
- On a **separate prototype**, compare the Python UI shell and Electron
  client with the same placeholder, licensed Satou-neutral sprite.
- Test transparent always-on-top window, click-through outside the
  character, drag, multi-monitor DPI, minimization, tray, focus,
  power/sleep, close/unload and event delivery.
- Maintain a one-directional read-only status/event channel; no
  arbitrary file/process/screen access from GUI.
- Profile idle CPU/RAM, UI frame time and cold startup with voice and
  Ollama separately on/off.

**Exit:** one renderer selected with documented measurements and
fallback; reliable start/stop on the user's Windows machine. A GUI
that needs significant extra GPU residency is rejected.

### S11 — Visible Satou Avatar MVP — P1

Tasks:
- Implement Satou's own approved 2D character assets; idle/listening/
  thinking/speaking/error animations from event bus.
- Independent mouth-state animation, speech subtitle and compact chat
  bubble; audio playback remains authoritative.
- User actions: show/hide, reposition, size, mute, PTT, stop, Esc;
  terminal F7 remains the stable correction path initially.
- No perpetual screen or camera capture; no autonomous roaming initially.
- Responsive reduced-motion and static-avatar fallbacks.

**Exit:** ten text/voice turns while avatar animates, interrupt/mute/
resize without duplicated turns, no visual freeze or increased STT
error caused by the renderer. Compare CPU/RAM/VRAM versus headless baseline.

### S12 — Multi-model and resource-aware routing — P1

Tasks:
- Keep Ollama local chat model as default; adapters may opt into
  alternative local, vision and external models.
- A shared context builder serves all models; capability registry says
  which models support tools/images/structured output/languages.
- Resource budget and scheduling: load on demand, block incompatible
  simultaneous GPU workloads, unload idle optional models; log actual
  allocations and model-switch latency. No assumption that RTX 3050 4
  GiB can hold a 2B/4B LLM + GPU voice + vision simultaneously.
- Preserve `!local` / explicit cloud switching and require explicit
  user intent for remote data disclosure. Keep CPU Whisper/Supertonic
  as the stable voice baseline.
- Benchmark bounded Chat/Tool/Memory/Code explanation across candidate
  models, not vague 'best model' rankings.

**Exit:** model switch keeps relevant context without replaying tools,
private content never automatically crosses providers, and memory/
resource ceilings are respected in real Windows tests.

### S13 — Companion identity, personality and memory — P1

Tasks:
- One editable Satou persona profile, independent from system tool
  definitions and permission rules; configurable tone without
  unverified personal claims.
- Memory categories for preferences/projects and per-fact provenance;
  inspect/edit/delete controls, opt-in capture and no background
  inference of sensitive data.
- Emotion/gesture rendering responds to actual event/speech states,
  not invented access to screen or camera.
- Graceful degradation when local model is unavailable.

**Exit:** persona consistent across local/cloud switch and restart;
memory edits/deletions persist and do not resurrect; user can turn
off auto-capture and proactivity.

### S14 — Desktop actions and task workflow — P1/P2

Tasks:
- Reuse/extend Satou's existing read-only registry and consent gates.
- Only add narrowly scoped launch/focus/inspect and safe file actions
  through a central permission broker, explicit previews and
  per-action audit. No arbitrary shell or broad self-modification.
- Stable tool result IDs, cancellation, timeouts and post-action
  verification. Consequential writes/deletes need separate approval;
  conservative rollback or Recycle Bin where supported.
- Treat OCR, pages, file contents and model suggestions as untrusted.

**Exit:** sandboxed desktop flows pass approval/cancel/denial/late
result tests and do not perform unintended actions.

### S15 — Perception / screen intelligence — P2

Tasks:
- Build on verified screenshot crop + OCR + UIA; add bounded per-window
  observation only when user opts in with visible status and stop.
- Preview scope, crop, timestamp, staleness, occlusion, multi-monitor
  geometry and event-driven rate limiting; process image locally
  unless explicit cloud vision permission.
- Optional small vision model tested against GPU budget. Camera and
  general object/image find remain exploratory until reliable.

**Exit:** no read without fresh scope authorization; small-text and
multi-monitor scenarios validated; observation expiry and privacy
controls work.

### S16 — Natural companion behavior — P2

Tasks:
- Opt-in wake word, voice interruption/turn taking, progress/status
  voice and avatar expression synchronization.
- Optional bounded proactive comments with cooldown, quiet hours,
  fullscreen/call/game suppression; zero-default activity if not
  explicitly enabled. Event metadata only without screen permission.
- Optional safe desktop roaming (off by default) with no UI task
  interference. Camera remains later/optional.
- Return to STT quality work **only if it blocks a needed feature**
  or data demonstrate an actionable improvement.

**Exit:** prolonged sessions without surprise screen reads, annoying
repetition, busy playback, hung hotkeys or runaway background compute.

### S17 — Performance, reliability and private packaging — P0

Tasks:
- Soak/regression tests: long chat, voice turns, cancellation,
  sleep/wake, multi-monitor, offline mode, OOM and recovery.
- Collect repeatable CPU/RAM/VRAM, load time, TTFT, STT, TTS first
  audio, GUI frame time and idle power for baseline vs new version.
- Provide optional private Windows launcher/build and maintainable
  settings, backups, uninstall and recovery. Document upstream
  source/license inventory for any future distribution.
- Keep resource-heavy integrations disabled by default.

**Exit:** owner-qualified private desktop build on actual hardware,
measured gains/tradeoffs and no regression in permission boundaries.

## Reuse/port decision matrix

| CapriCore area | Proposed Satou action | Reason |
| --- | --- | --- |
| `packages/core/src/turn-coordinator.mjs` | Port concept to Python, tests | Preserve Python core and stage ordering |
| `docs/context-management.md` | Adapt policies, not fixed 32K configuration | Satou hardware/context must be measured |
| `apps/desktop/avatar-*.mjs` | Reuse GPL-covered implementation **only if Electron wins**; otherwise port | Electron APIs and graphical dependency chain |
| Avatar sprites / character audio | **Do not copy by default** | Separate rights from program GPL |
| Model/GPU budget UI | Adapt principles; implement Satou-specific probes | 4 GiB VRAM, CPU voice baseline |
| `docs/personality.md`, `docs/initiative.md` | Adapt behavior/UX concepts, retain independent safety settings | No trust in persona instructions for authorization |
| `apps/desktop/action-broker.mjs` | Adapt permission contract; keep Satou registry | Avoid duplicating trusted control authority |
| `docs/screen-observation.md` | Optional future bounded observation | Existing UIA/OCR first |
| Full OpenClaw runtime and entire installer | Defer | High complexity and migration risk |

## Gate for all phases

1. Protect all existing user files and settings; use separate branches
   and reversible flags for invasive features.
2. No silent mic, screen, camera, cloud, file write or tool execution.
   F8 confirms words; tool authorization is **separate**.
3. Run targeted Python unit tests and `python -m unittest discover -s
   tests -q`; log counts and skipped tests truthfully, then test
   real Windows microphone/UI separately.
4. Compare the same workload against the last stable baseline,
   reporting p50/p95 where sample counts justify them. Never interpret
   n=1–2 p95 as representative.
5. Fail closed on cancellation, process crashes, stale observations,
   unsupported model capabilities and revoked permissions.

## Immediate first iteration

**S10.6A only.** Inventory copied code candidates and dependency/license
chain; add a read-only baseline profiler and an integration-contract
test fixture, then ask the owner to run Windows tests. No new model,
GUI runtime, avatar assets or permissions are installed in S10.6A.

Later work may start S10.6B after the baseline is reproducible.
