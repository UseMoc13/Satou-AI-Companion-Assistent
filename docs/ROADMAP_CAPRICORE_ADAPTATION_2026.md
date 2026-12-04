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

## Architecture decision — UPDATED after Capri Desktop review

**Python remains authoritative** for conversation, STT/TTS, local/cloud
inference, SQLite memory, screen permissions and all tool execution.
The visible character is a separate, optional **Windows frontend**.

**Provisional first implementation:** C# WinForms on .NET 10, using
the existing Python core behind a strictly allowlisted, local IPC
contract. This choice is **not yet final** until real Windows measurement
against equivalent PySide6 and (if warranted) Electron prototypes.
CapriCore (Electron) is the reference for conversation coordination,
event handling, and permission boundaries. Capri Desktop (C# WinForms)
is the reference for window geometry, 2D animation and companion UX.

A direct fork of CapriCore/OpenClaw or a replacement of Satou's Python
AI stack is **not required**. Do not copy unrelated tool executors,
remote-control integrations or plugin runners merely for the avatar.

**Visual design decision:**
- **Primary mode:** `chibi`, 2D PNG sprite/sprite-sheet and optional
  layered mouth/eye frames. Height in physical display pixels configurable
  from **80–600 px**, default **200 px**. This includes mini desktop pets
  and taller Capri-like chibi companions in **one resizable mode**.
- **Optional mode:** `full`, independent high-resolution 2D asset
  profile displayed at **300–900 px**, initial default **450 px**.
  Larger mode is not just stretching a low-resolution sprite.
- Preserve aspect ratio, a fixed ground anchor, consistent hitbox and
  per-monitor DPI coordinates. User should later be able to resize with
  settings presets, mouse wheel and drag handle, including persistence.
- Live2D is **not an MVP dependency**. Skin/profile format should permit
  future additional renderers after proper benchmarking.
- A single backend persona, history, voice and tool registry across
  avatar visual modes. Changing size/mode must never reload the LLM.
- All artwork must be original/appropriately licensed or temporary
  non-sensitive geometric placeholders. Avoid uploading Capri
  fan-character assets into Satou's tracked repository.

**Current implementation (preview, not final GUI):** `apps/satou-desktop`
contains a WinForms .NET 10 standalone form with a geometric placeholder,
wheel/context-menu resizing, mode/anchor previews and a subprocess
connection to `satou.desktop_bridge.stdio`. That Python process accepts
only `bridge.ping`, `avatar.preview` and `bridge.shutdown`.
It does **not** connect to the AI, microphone, screen, cloud or tools.
The bridge is not intended as a privileged general-purpose API.
Windows compilation and UI performance still require owner testing.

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

**Two different upstream licenses:**
- CapriCore: GPL-3.0-only for its original code, explicitly not a blanket
  license over Capri/Cyberpunk character artwork, voices, designs.
- `lachydotmcg/capri-desktop`: PolyForm Noncommercial 1.0.0, including
  required attribution notices for reused parts. The license expressly
  permits personal, noncommercial research and experimentation; it does
  not authorize unrestricted commercial redistribution or override all
  third-party fan-character rights. Recording exact source revisions,
  license text/notices and provenance is required if code is reused.
  Do not assume PolyForm and GPL source are distribution-compatible as
  a combined derivative.
- For the **initial prototype**, use only original generated geometric
  placeholders, not upstream sprite/voice packs. Uncertain Capri assets
  remain outside Git until their terms are checked.

API keys, private WAVs, screenshots, model weights and personal memories
must remain outside tracked Git files. Keep a visible license/provenance
ledger in the private repo.

## Current checkpoint — 22 Nov 2026

Owner-verified D3C12 visual baseline: 386 smoke checks PASS, build successful
and voice/avatar startup successful. Window-aware avatar, hold-to-rest,
random event control and configurable dock opacity implemented. No matched
headless versus avatar resource measurements or ten-turn acceptance evidence
provided; S11 performance exit remains open.

S12-A independent read-only inventory now implemented on
`feature/s12-a-model-resource-inventory`; no activation of model scheduling
or new provider/routing behavior. See
[S12-A validation](S12_A_MODEL_RESOURCE_INVENTORY_20261122.md).
The original sequence and permission constraints below remain authoritative.

## Feature-first revision — 22 Nov 2026 (supersedes sequencing below)

Owner chose Qwen3.5 4B non-thinking as the temporary primary LLM and deferred
further comparative benchmarking and automatic model scheduling. S12-C2
owner validation: 1157 tests (2 skipped); retain all diagnostic tools. The
original sequence below is retained as historical design and acceptance
criteria, not a requirement to finish model benchmarking before features.

New direction: Satou and Capri are two selectable characters in the same
application; one AI runtime, separate identity/personality, avatar, voice
preferences and character-specific memory, shared user facts under explicit
policy. Existing consent, local-first and cancellation boundaries remain.
Capri Desktop (not CapriCore) is the primary reference for voice, desktop
presence, editable memory and integrated companion UX. Do not fork or
wholesale replace the working Python/WinForms core. No two-model residency
requirement for two characters.

Current work: [S13-A dual character and voice audition](S13_A_DUAL_CHARACTER_VOICE_20261122.md).
Next: persistent Kokoro and audio effects integration, unified conversation
context and character selection, personality/emotion, PC and visual tools,
natural voice and initiative, packaging. Keep original permission and privacy
acceptance gates. Optimization resumes after key features work.

## Historical roadmap — sequence and exit criteria

### S10.6A — Baseline, audit and integration boundaries — NEXT (P0)

Tasks:
- Snapshot current branch, test count, verified OS/software versions,
  current `.env` *key names only* (never secrets), and security policies.
- Inventory Satou entry points: `satou/core/assistant.py`,
  `satou/core/router.py`, `satou/voice/engine.py`,
  `satou/tools/structured_router_s10.py`, memory store/retrieval and UIA/OCR.
- Catalog **both CapriCore and Capri Desktop** candidates with
  **direct reuse / port / concepts only / defer** disposition. Record
  GPL versus PolyForm licenses and any special character/voice rights.
- Define explicit IPC/Event contracts and data minimization. Build
  **tool-free preview** before any real voice/core binding.
- Register Windows baseline warm and cold performance (chat TTFT,
  voice E2E, idle/warm RAM/VRAM, CPU and cancellation).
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

### S10.7 — Windows desktop avatar feasibility spike — P0

Tasks:
- **First prototype: C# WinForms .NET 10 + Python preview bridge**,
  checked in under `apps/satou-desktop`. This uses original temporary
  placeholder geometry, no imported Capri art. It is a display shell,
  not the new Satou voice entry point.
- Benchmark equivalent **PySide6** and (only if useful) **Electron**
  display shells at identical displayed size, sprite complexity and FPS.
- Test 80/120/200/300/600 px chibi mode and 300/450/900 px full
  mode, maintaining aspect ratio, ground anchor and correct mouse hitbox.
  Clamp oversized windows to the working area as appropriate.
- Test per-pixel transparency (vs key-color MVP), window drag,
  optional click-through, DPI 100/125/150%, multi-monitor, hide/show,
  focus, tray, lock/sleep and clean process shutdown. These advanced
  requirements are **not** claimed by the initial placeholder.
- Keep GUI → Python communication allowlisted and **tool-free**.
  Do not send screenshots, WAV, personal memory or cloud prompts in
  this first iteration. Confirm stale/oversized IPC messages fail closed.
- Profile idle CPU/RAM, UI frame time and cold startup separately
  from Whisper, TTS and Ollama; test 10–30 FPS idle/active targets.

**Exit:** owner compiles and tests WinForms preview; focused/full
Python regression passes; a comparative benchmark supports renderer
selection. No new privileged UI bridge is introduced by accident.

### S11 — Visible Satou Avatar MVP — P1

Tasks:
- Replace placeholder with **Satou's own approved chibi sprite sheet**,
  high-resolution full-size asset profile and a versioned profile
  manifest. Ensure body, mouth, eyes and ground anchors align.
- Implement idle/listening/thinking/speaking/error animation through
  the validated Python→GUI event bus. Character size/mode changes
  must not alter AI context or voice pipelines.
- Independent mouth-state animation, speech subtitle and compact chat
  bubble; audio playback remains authoritative.
- User actions: show/hide, reposition, saved resize presets and
  mouse-driven scaling, chibi/full switch, mute, PTT, stop, Esc.
  Terminal F7 remains the stable correction path initially.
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
| `apps/desktop/avatar-*.mjs` | Adapt renderer/events only if Electron wins | Electron APIs and graphical dependency chain |
| Capri Desktop `app/Ledges.cs` / `app/Arrange.cs` | Evaluate Win32 geometry port to WinForms | Cross-file dependencies; PolyForm notices |
| Capri Desktop `app/Animations.cs` / sprite loaders | Evaluate extract/port only after dependency audit | Editor and runtime not wholly independent |
| Capri Desktop `app/ModApi.cs` | Defer or adapt concept | Arbitrary code plugin execution increases attack surface |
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

## S11-C2B refinement — compact paged chat / readable settings / pipe fix

**Owner feedback on S11-C2 initial release (21 Nov 2026):**
- The WinForms build succeeded; 16/16 C# smoke tests, 7/7 targeted
  GUI chat Python tests and 1068 Python regression tests (2 skipped)
  passed. The previous `invalid_mode` smoke crash was fixed.
- Live text chat nevertheless hung after input because
  `VisualVoiceFeed._write_loop` lacked `self` and the background
  sender crashed. Voice continued to run normally.
- Settings labels were unreadable against a light page; the chibi
  resize grip was not the requested interaction; chat needed one
  question/answer per page, navigation arrows and a full-log toggle.

**Refinement changes now committed (pending fresh Windows tests):**
- Fix writer bound method signature and add real Python queue/pipe
  writer+reader regression tests, oversized input rejection and
  explicit cancellation reply on ESC.
- Replace the right-click chat panel with a compact dark layout:
  per-turn Q/A, previous/next, Show All / 1 Chat (up to 50 GUI
  turns in local UI memory), Settings, text composer and status.
- Remove chibi's floating size grip and drag-to-resize handler.
  Introduce volume-like minus / slider / plus in Chat and Appearance.
  Avatar body remains draggable.
- Make all Settings pages explicitly dark with high-contrast text.
  Categories: Appearance, AI Models, Voice, Runtime and Controls.
  Expand the safe non-secret .env allowlist (including embed model,
  STT beam/language mode, Supertonic speed/steps, token limits,
  streaming/warmup, keep-alive). Save requires a Python restart.
  Global voice hotkey remapping, credentials, tool/screen/cloud
  privileges and arbitrary .env editing are not provided.
- Include avatar anchor, Always on Top and reset position in
  Appearance. Custom chibi/full sprite profiles remain local.
- Preserve strict policy boundaries: GUI cannot initiate tools or
  cloud; only normal typed local chat. No persistent GUI transcript.

**Next verification gate:**
[`docs/S11_C2_UI_REFINEMENT_20261121.md`](S11_C2_UI_REFINEMENT_20261121.md)
covers .NET build/smoke, Python full/unit tests and live chat navigation,
voice interaction, settings text readability and resize controls.

## S11-C2 — Desktop interaction, typed chat, allowlisted settings (Windows tests pending)

The **initial** S11-C1 smoke had an invalid_mode error, but the owner
has since rerun it successfully (16/16 smoke checks); this section
describes the historical first iteration before S11-C2B.

S11-C2 changes committed:
- Right-click avatar opens ChatPanel (text entry, Kirim, gear Settings,
  minus/plus resize buttons, and menu for legacy avatar actions).
- Historical implementation used a bottom-right visual grip;
  this was replaced with a slider in S11-C2B above.
- SettingsForm: custom chibi/full asset folders and reload; AI/model,
  STT/TTS and context allowlist; current keybinds displayed read-only.
- A local JSON Lines chat.submit from WinForms to Python, with strict
  500-character input validation and no slash/bang commands.
- One shared VoiceEngine turn slot: GUI chat only when voice is idle;
  uses the normal local Assistant.reply_stream path, preserving
  trusted clock/arithmetic shortcuts; result text returned to panel.
- GUI cannot issue screen or tool actions, authorize anything, edit
  secrets, or force cloud routing. Existing microphone/terminal
  protections and F7/F8/F9 are unchanged.
- Non-secret .env allowlist edits require a restart and preserve
  unmodified secret/unknown .env lines; no general .env editor.
- Tests: Python gui chat protocol and voice state isolation,
  expanded .NET smoke for preferences and .env validation.

Next gate: docs/S11_C2_CHAT_SETTINGS_UI.md with updated WinForms build,
Python regression, .NET smoke, and live GUI chat/settings acceptance.

Deferred: standalone typed-only desktop mode, streaming token bubbles,
editable F7/F8/F9 keybinds, GUI-permissioned tools, and opt-in subtitles.

## S11-C1 implemented — 21 Nov 2026 (Windows tests pending)

**S11-B owner Windows validation PASSED:** owner supplied a log of
20 targeted tests passing, 1061 full Python tests passing
(2 skipped), .NET 10 WinForms build success, PNG manifest
validation for chibi/full and live visual phase animations
(including idle, thinking, response and transcript review).

**S11-C1 implementation ready for Windows acceptance:**
- Local-only `apps/satou-desktop/AvatarPreferences.cs` stores strict
  validated preferences in ignored
  `workspace/avatar/preferences.json` **only on GUI close**:
  selected chibi/full mode, two independent resized heights, anchor,
  x/y coordinates and Always on Top. No private audio/text or tool
  permissions are serialized.
- Saved position is clamped against current multi-monitor working
  areas; missing-monitor recovery uses the primary screen.
- WinForms redraw interval now follows sprite state FPS with lower
  idle cadence (at least 165ms per update); hidden or minimized UI
  pauses timer. No verified CPU improvement is claimed yet.
- GUI context menu includes reset-position to primary monitor.
- A dependency-free .NET smoke test project
  `apps/satou-desktop-smoke` validates real persistence and
  schema/coordinate logic. It is not a GUI animation benchmark.
- Owner test instructions:
  [`docs/S11_C1_AVATAR_PREFERENCES.md`](S11_C1_AVATAR_PREFERENCES.md).

**S11-C2 deferred:** explicit opt-in, bounded ephemeral subtitles
with independent privacy control. Do not silently start passing
transcripts, screenshots or model outputs into GUI. Existing
voice-phase-only IPC remains unchanged.

## S11-A verified / S11-B implementation record (historical) — 21 Nov 2026

**S11-A owner Windows validation PASSED:** targeted 24 tests all OK;
full Python regression 1049 tests OK (2 skipped); WinForms .NET 10
build succeeded; owner confirmed the full live voice/avatar interaction
checklist (F9, F8, F7, idle/processing/speaking, resize and safe close).

**S11-B implementation (subsequently accepted on Windows):**
- `apps/satou-desktop/SpriteAssets.cs`: local-only bounded 8-bit RGBA
  PNG sprite-strip renderer with original geometric fallback.
- `satou/desktop_bridge/sprite_manifest.py`: strict stdlib validator.
- `scripts/generate_avatar_demo_s11b.py`: original procedural art for
  offline disposable chibi/full test assets, no Pillow.
- `tests/test_avatar_sprite_s11b.py`: asset schema/path/header,
  dimension/frame/FPS and overwrite-safety regression.
- Two independent profiles at `workspace/avatar/chibi` and
  `workspace/avatar/full`; each animation can use its own frame
  count and FPS. Modes share the same voice/session/permissions.
- A manually triggered Reload menu lets an artist replace local
  sprites without touching the Python AI core.

**Acceptance completed:** owner ran the S11-B Windows tests, built
WinForms, validated local sprite manifests and confirmed live
chibi/full animations. S11-C1 is now the active verification gate
above.

## S11-A implementation record (historical; now owner-verified)

The S10.7 standalone WinForms prototype has now **passed the owner's
Windows tests**, including successful build with .NET 10.0.404 and
working resize/drag/mode controls. The owner reported **8 targeted
bridge tests passing** and **1041 full Python tests (2 skipped)**.
These results predate the new S11-A integration and are **not** proof
that voice-linked mode already works.

S11-A adds:
- `python main.py --voice --avatar`, opt-in only; unchanged
  `python main.py --voice` remains the stable headless mode.
- `satou/desktop_bridge/voice_feed.py`, a one-way JSONL
  voice-phase stream via **stdin of a locally spawned GUI child**.
  Bounded queue and worker prevent GUI slowness from blocking voice.
  No TCP listener, no transcript/audio/permissions sent to UI.
- Optional `VoiceEngine` phase observer; events represent
  `idle`, `recording`, `processing`, `confirming`, `speaking`.
  Callback failures do not change voice state or tool permissions.
- WinForms consumes the stream and displays colour/mouth/label changes,
  while preserving chibi/full mode and mouse resize.
- Focused regression tests for state changes and strict status payloads.

**S11-A acceptance completed:** the owner ran the Windows tests and
confirmed the voice/GUI checklist. Sprite-sheet loading is now covered
by the new S11-B gate above; custom final artwork, subtitle sync,
GUI voice controls and performance tuning remain future work.

## Progress snapshot — 21 Nov 2026

**Implemented on branch** (not a completed Windows acceptance gate):

- `satou/desktop_bridge/protocol.py`: strict JSONL v1 envelope,
  allowlisted visual-only requests, size/mode/anchor validation.
- `satou/desktop_bridge/stdio.py`: isolated subprocess bridge with
  ephemeral state; no AI, tools, screenshots, network or persistence.
- `tests/test_desktop_bridge_s10_6.py`: safety, size bounds,
  malformed requests, oversized input and shutdown tests.
- `apps/satou-desktop`: preliminary WinForms .NET 10 tool-free GUI,
  original geometric placeholder, mouse-wheel resize, chibi/full
  preview, context menu and stdio handshake. Requires Windows testing.
- No Whisper/Supertonic/Ollama or existing permission code changed.

**Not yet complete:** owner Windows compile/unit regression, real
performance baseline, portable per-monitor pixel-perfect scaling,
external user-supplied sprites, face/mouth state integration,
persistent settings, full-size artwork, tool/session coordinator and
benchmark-driven final GUI selection.

Next owner-assisted validation is documented in
[`docs/DESKTOP_VISUAL_S10_7_PREVIEW.md`](DESKTOP_VISUAL_S10_7_PREVIEW.md).


## S11-C7.2 accepted / S11-D1 implementation — 21 Nov 2026

Owner confirmed the Settings scroll hotfix and successful Windows build.
C7 previously passed 34 desktop smoke and 18 GUI chat tests; live typed and
voice responses were demonstrated. S11 remains open for visual performance
and remaining companion features. D1 adds Balanced/Eco/Static motion profiles,
backward-compatible visual persistence and a read-only process measurement
script. See [S11-D1](S11_D1_AVATAR_MOTION_PERFORMANCE_20261121.md).
Windows acceptance and actual resource comparison are pending; no claimed
CPU/RAM/VRAM reduction yet. S12 starts after the remaining S11 gate.
