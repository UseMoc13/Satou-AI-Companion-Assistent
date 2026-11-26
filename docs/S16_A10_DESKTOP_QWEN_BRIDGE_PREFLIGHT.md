# S16 A10 — Desktop Chat Qwen bridge preflight and regression baseline

**Date:** 2026-11-26
**Branch:** `feature/s16-a10-desktop-bridge-preflight`
**Parent:** `feature/s16-a9-local-qwen-persona-qa`
**Status:** architecture inspected and documented; **no runtime routing change**; A9 owner Windows/live QA still pending.

## Why this checkpoint exists

User requires a durable record of progress and behavior so that older features are not inadvertently lost in later milestones. This preflight deliberately changes **documentation only**, not desktop routing, permissions, audio, avatar, or storage. It protects the last known acceptance boundary before a new model is allowed into desktop Chat/All Chat.

## Verified evidence and current architecture

Examined files on parent A9 through the GitHub repository:

1. `apps/satou-desktop/ChatPanel.cs`: `submitChat` callback is common to the desktop chat pipeline. `TrySubmitQuick` calls `SendCurrent` instead of inventing a second request ID/path; character switching resets pending display state and retains per-character visible GUI turns. Capri answer/history modes are presentation-only.
2. `apps/satou-desktop/AvatarForm.cs`: typed messages are serialized as `chat.submit`; result dispatch recognizes `chat.result` and `chat.error`.
3. `satou/desktop_bridge/voice_feed.py`: `validate_gui_chat` accepts only bounded normal text; slash commands and provider overrides are forbidden. `bind_chat_callback` queues the callback; the stdout reader does not directly run inference. Its GUI result queue and request IDs are existing contracts.
4. `satou/voice/engine.py`: `gui_chat` is revalidated in the authoritative event loop, declines a request while voice/worker is busy, and can route recognized productivity intent through its existing protected proposal path. `_process_gui_chat` uses either `run_gui_stream(self.assistant,...)` (Supertonic live-stream branch) or `self.assistant.reply_stream(text,...)`. A successful text result is published before synthesis; TTS failure must not overwrite it. Cancellation uses a threading event. **There is no A8 CLI Qwen dispatch at this desktop boundary.**
5. `docs/S16_A9_QWEN_PERSONA_QUALITY.md`: A9 persona counters are RAM-only and CLI-only; 12 focused/92 combined mock tests are targets, **not owner Windows acceptance**. A8 was owner-accepted at 12/12 and combined 80/80 on Windows. Production startup remains `gemma3:4b`; destination architecture remains Satou local Qwen / Capri Groq with explicitly guarded local fallback.

Evidence limitation: static code inspection through GitHub, not executed on the owner's Windows host. Do not claim A9 acceptance, desktop Qwen functionality, live mic/GPU, or .NET QA from this checkpoint.

## Invariants for any future A10 implementation

- **Explicit opt-in and instant rollback:** Default off. Never automatically switch desktop Satou to Qwen. A clear off action must restore the prior assistant path; existing Gemma configuration remains available until the user accepts migration.
- **Satou only:** Match the authoritative character identity at request time and just before response publication. Capri's existing chat/voice/Groq contracts remain untouched. No Qwen request can leak into Capri history after character switch.
- **One request = at most one answer:** Preserve `chat.submit` / `chat.result` / `chat.error`, request ID correlation, watchdog, pending-turn ownership and quick-composer/All Chat shared pipeline. Prevent duplicate streaming + final output and late result after cancellation or character switch.
- **Voice safe:** Retain VoiceEngine phase exclusion, mic confirmation F8/F9 behavior, Supertonic synthesis, bubble/overlay positioning, subtitles, and interrupted speech semantics. The `run_gui_stream` special case must be explicitly resolved, not bypassed silently.
- **Read-only conversational isolation:** Any Qwen desktop pilot must begin as no-tools, no-screen, no-file, no-memory-write, no web/cloud, no productivity mutation. It cannot call the generic assistant/tool path as a fallback when local inference fails.
- **No silent history writes:** Keep a bounded per-session RAM Qwen transcript, isolated from `Assistant.reply` legacy history and Capri visible history; do not persist content or include it in quality counters. Clear it on opt-out and character switch.
- **Fail closed:** Wrong character, provider failure, missing exact Ollama tag, unsafe local host, concurrent voice, busy worker or stale response must return a controlled error. No cloud fallback, permission escalation, automatic model pull, or screenshot/file access.
- **No secret disclosure:** Never log prompts, API keys, full responses, private memory or request payloads in QA reports; only aggregate statuses. H39 synthetic-only cloud privacy guard stays enabled.
- **No destructive repository operations:** Preserve owner's untracked `.env` backups, `benchmarks/`, recordings, manifests, private databases, workspace files, sprite assets, and unsaved local changes. No `git clean`, `reset --hard`, blanket staging, or rewriting old feature branches.

## A10 staged plan (not yet implemented)

**Gate 0 — A9 QA:** Owner runs A9 12 focused and 92 total Python tests, plus manual chat/persona audit. Record real result and unexpected provider mentions/closing questions without committing private examples.

**Gate 1 — contract-only tests:** Cover event loop routing through existing `chat.submit`, character/phase locks, request ID correlation, cancellation, mid-flight switch, stale result, timeout, and hidden data access. Prefer mocks and test doubles.

**Gate 2 — isolated optional desktop adapter:** Introduce a local Qwen adapter behind one authoritative, reversible per-session switch only for Satou typed Chat/All Chat. Do not duplicate ChatPanel transport. Resolve Supertonic live-stream branch explicitly, and preserve synthesized speech choice. Default remains legacy.

**Gate 3 — manual Windows acceptance:** Only after mocked Python tests, full regression, .NET build, desktop smoke and real UI checks. Validate Chat and All Chat, floating/moved window, quick bubble, character switch, on/off, busy voice, cancellation, F8/F9, mic timeout, pending results, and no data persistence.

**Gate 4 — promotion decision:** Require user approval and documented acceptance to change production defaults; Groq/Capri automatic routing is a separate later milestone.

## Minimum owner's Windows baseline commands

```powershell
git status --short --branch
git log -5 --oneline
git fetch origin
git switch --track origin/feature/s16-a10-desktop-bridge-preflight
python -m unittest discover -s tests -p "test_s16_a9_qwen_persona_quality.py" -v
python -m unittest discover -s tests -p "test_s16_a*.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

Before claiming the desktop is accepted, also rerun the project's documented full Python regression and desktop smoke validation on Windows; record exact counts, warnings, UI observations, microphone and machine state separately. This **documentation-only** branch does not add A10 tests or change A9's expected 12/92 counts.

## Rollback / feature preservation

Parent baseline: `feature/s16-a9-local-qwen-persona-qa`; last owner-accepted S16 feature baseline: A8 (80/80 Windows). Git branch references preserve committed snapshots; they **do not back up untracked data**. Never delete the local data or use forced checkout while the working tree contains user changes. In case of regression, disable experimental routing first, inspect `git status`, then use the last accepted branch without deleting local files. Record future fixes with exact branch, changed files, tests, owner acceptance and unresolved issues here or in `docs/PROJECT_STATUS.md`.

## Progress log

- 2026-11-26: Audited desktop send/receive and VoiceEngine Chat worker (static inspection). Created A10 preflight branch from A9. Documentation-only guardrails established; Qwen desktop bridge intentionally **not activated**. Owner A9 QA pending.
