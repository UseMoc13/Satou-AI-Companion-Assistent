# H39-NE1F.2 — Capri Avatar-Aware Local Dialogue (Actual Pose / Support)

Date: 2026-11-29 Asia/Jakarta
Branch: `feature/h39-ne1f2-avatar-presence-dialogue`
Base: `feature/h39-ne1f1-capri-social-turn-calibration`
Status: **CI PASS Windows + Ubuntu + native .NET build**; owner runtime scene-to-chat acceptance pending.

## User-observed problem

Owner tested Groq-enabled Capri typed chat:
- `halo` → `Halo! ...`
- `kamu sedang apa?` → `Sedang merespons di chat.`
- `ada kegiatan?` → long self-conscious text about being an AI and a forced follow-up question.

Startup console confirms those typed turns used `groq_active`. Previously the cloud model had **no trusted view of Capri's actual animated avatar** and so a generic public instruction about not inventing human activity caused dry/defensive answers.

## Grounded implementation

Use the **existing WinForms AvatarForm renderer state**, without a screenshot, OCR, window content, logs or file reads:

1. At the instant the user presses Send in the Capri desktop chat, WinForms calls `SnapshotCapriAvatarForLocalChat()`, reading its **own** `scenePose`, `sceneSeated`, `sceneOnDock`, `sceneOnTaskbar`, `sceneWindow`, `windowSeatIsFolder`, `sceneIconBounds`, `walk.Active`, `capriGravity.Floating/Falling` and active transition flags. It never calls GetWindowText, fetches an Explorer path, captures pixels, or looks at another app's content for dialogue.
2. For a **managed Capri-only** normal typed chat request (not slash/catalog/research), WinForms emits a separate `avatar.scene` packet with **only** a validated pose and support `enum`, using the **same chat request ID**. This event is **not part of `chat.submit`** and cannot become a Groq provider argument.
3. The Python desktop stdout reader validates exact structure, enum allowlists, packet byte limit, and character=`capri`. It enqueues a distinct `gui_avatar_scene` owner event; the VoiceEngine also revalidates it.
4. The owner attaches only the latest matching managed-feed scene, with a **5-second freshness limit**, to the immediately following chat request and consumes it once. Mismatched IDs, non-Capri character, stale events or absent visual client provide NO avatar context.
5. A narrowly scoped local reply generator answers direct `kamu sedang apa?`, `lagi ngapain?`, `kamu duduk di mana?`, etc. **Only the next recent (90-second) `ada kegiatan?` follow-up** receives a contextual local status answer. Queries about files, screenshots, private windows, credentials and generic technical topics retain existing normal routing.
6. The reply is generated from fixed, varied Indonesian phrases with only real pose/support categories. `seated+dock` says seated on dock; `lying+explorer_window` says lying over a File Explorer window without knowing the folder; `floating` says floating, etc. Its ending is varied deterministically by opaque chat-request ID. It never invents music playback, video watching or accessing file content.
7. The local answer uses **the same authoritative GUI result / voice synthesis** paths as ordinary chat, shown as `chat.backend=local`. Normal unrelated questions still use the user's previously approved Groq/Qwen route. Voice/F9 transcription is not newly routed through this feature.

## Privacy boundaries

- **No desktop-derived state is transmitted to Groq**, even when the separate Groq typed-chat session is enabled. This feature's responses are computed entirely inside Python.
- Local scene events are per-request, constrained to allowlisted pose and support enums, ephemeral, not stored in SQLite or personal memories, not used for tool or consent authorization.
- The `explorer_window` enum merely means Capri's seat is attached to a recognized Explorer-class window, *not* access to its title, path or content. A specific folder or file is never claimed.
- No user-typed query is copied into a model system prompt by this local reply. No model receives real screen/camera/file data. Existing Groq opt-in, filters, fallback and manual memory consent do not change.
- If renderer snapshot is missing, disconnected, or cannot be matched to the chat request, Python falls back to the existing normal chat, rather than fabricating a location.
- If a local avatar reply is followed by an unrelated Groq conversation, that local-only answer is **not backfilled into cloud history**. This can limit model continuity, but is deliberate to avoid uploading desktop information.

## Automated checkpoint — 2026-11-29

**GitHub Actions run SUCCESS:** https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/runs/46217938327
Verified source commit `73f416dbda04f2568f692470c9bdd64915d799a3`:

| Gate | Result |
| --- | --- |
| Windows Python scene/voice/privacy and existing dialogue regressions | **81/81 PASS** (26 new + 17 NE1F.1 + 26 six-tone + 12 Groq conversation QA) |
| Ubuntu same Python checks | **81/81 PASS** |
| Windows .NET 10 WinForms desktop | **Build succeeded, 0 errors** (one pre-existing nonfatal CS0649 warning) |
| Groq HTTP calls / personal memory updates | **0 / 0** |
| Actual owner desktop interaction with different physical avatar poses | **Not yet accepted** |

Only the deterministic renderer-snapshot → managed pipe → Python local
response contract was tested. This is not evidence that a human-facing
pose is always synchronized exactly at TTS playback; the snapshot is taken
when the user sends the chat. The feature is currently **typed-chat only**
(voice/F9 follow-up integration would require separate controlled design).

### Prompt scope clarification

The new presence classifier deliberately leaves bare `apa?` and `di mana?`
alone unless the conversation already contains a recent local avatar answer.
This avoids hijacking a normal clarification or a question about other
entities. The Groq local cloud-inflight marker is not set when Python
answers a first-party avatar status question locally. For unrelated chat,
the opted-in Groq/Qwen route remains unchanged.

## Tests and acceptance

New `satou/core/capri_avatar_presence_h39ne1f2.py` validation/generation unit tests cover fixed schema, duplicates, source identity, invalid locations, all seat/lie/sleep and movement states, privacy-unsafe questions, short grounded replies, variation and contextual follow-up. Engine tests verify:
- One-shot matching owner snapshot; foreign GUI feed/Satou rejected.
- Local answer bypasses Groq even when session is marked active.
- A second user question reads a **fresh** pose and never reuses stale dock position.
- WinForms sends the enum-only snapshot separately from `chat.submit`.

Windows & Ubuntu Python QA + Windows .NET build workflow:
https://github.com/UseMoc13/Satou-AI-Companion-Assistent/actions/workflows/h39-capri-avatar-presence.yml

Run owner final acceptance after CI success:
```powershell
git fetch origin
git switch --track origin/feature/h39-ne1f2-avatar-presence-dialogue
.\Start-Capri-Full.cmd
```

Try without changing Groq permissions or any memory settings:
1. Place avatar **seated on the dock**, ask `kamu sedang apa?`. Reply should mention **dock** and use **local** backend.
2. Without moving, ask `ada kegiatan?`; it should naturally continue with the **current dock position**, not a long disclaimer or automatic question.
3. Drag/drop to **File Explorer window**, ask `kamu duduk di mana?`; it may say File Explorer, **never the folder name or contents**.
4. Move avatar to **floating** or **walking**, ask again and confirm it doesn't falsely claim dock.
5. Ask unrelated `Bisa jelaskan Python?` to verify normal selected model routing still works.

**Acceptance rule:** actual native WinForms UI/pose and correct backend must be observed by owner; offline tests and build alone do not prove runtime timing and variation. No repeated full memory regression is needed.
