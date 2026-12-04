# S15-C6.3 — Capri All Chat reading position and history continuity

**Branch:** `feature/s15-c6-3-answer-history-scroll-continuity`  
**Base:** `feature/s15-c6-2-2-nightcity-resize-repaint-stability`  
**Owner confirmation:** On 26 November 2026, the owner confirmed the C6.2.2 repeated-edge-line resize bug was **"sudah aman"** and requested continuing the project. This is **visual acceptance** of C6.2.2; no new Windows build or numeric smoke log was supplied in that message.

## Why this stage

The C6.2.2 code has only an **in-memory** `ChatPanel.turns` history. All Chat supports **Single** (one assistant answer with `<` / `>`) and **Semua** (read-only combined assistant answers) without a text input. Code review identified three reader-state risks:

1. Live re-rendering of `Semua` previously set the RichEdit scroll position **before** `EndUpdate`, while WinForms could recalculate wrapped lines on repaint. It also failed to follow newly arriving text when the document was previously short enough to have **no scrollbar**.
2. Starting a new turn, changing the voice phase to recording, or applying Settings performed a fresh render that could reset the All Chat scroll position to the top.
3. At the 50-turn in-memory rolling cap, removing the oldest turn could make the selected Single answer disappear. The prior fallback jumped straight to the **latest** answer instead of a nearby surviving one.

These are **source-derived regression risks**. They are not claimed to have been reproduced in the owner's Windows application.

## Changes

- New pure `CapriHistoryViewportPolicy`:
  - **Follow** only when a combined-history reader was at/within 8px of the bottom before an incremental update. When the old content fit without scrolling (`oldLimit=0`), follow the new end if the answer makes the content scrollable.
  - **Preserve** the reader's offset otherwise and clamp it after content shrinks.
- `ChatPanel.RenderConversation` now restores the viewport **after** the RichEdit `EndUpdate` call, when text wrapping has been refreshed. Retains Single's previously selected answer and does not force Single to follow streaming text automatically.
- All Chat gets `preserveView=true` when new question turns arrive, on `NotifyVoicePhase(recording)`, and when Chat Settings are applied. Reading earlier entries no longer automatically jumps to the beginning.
- `CapriAnswerHistoryPolicy.AfterRemovingOldest` adjusts the source turn index on the 50-turn cap; `ResolveSelection` chooses the selected/next surviving answer, falling back to the last only when no later answer exists. An unset cursor defaults to the latest as before.
- Reading interactions in the RichEdit text and its custom neon scroll track now count as activity for the existing Capri Chat auto-hide timer. No storage, server, network, permission, or model changes.
- The desktop smoke project includes the new pure scroll policy and asserts follow/no-follow behavior, post-update offset clamping, empty states, and cursor continuity across ring trimming.

## Protected behavior

- **S15-C5.7 accepted bubble:** 10/8px text padding, attached small expand tab, justified newest paragraph, four directional tails and screen placement — unchanged.
- **C6.2.2 accepted panel appearance:** dark Night City Capricorn/Cyberchip, chamfered edges with no resize trails — unchanged.
- **C6.2 / C6.2.1:** Chat retains answer + input, All Chat Single/Semua remains read-only assistant answers, `<`/`>` navigation, draft preservation, and trusted tool confirmations — unchanged.
- **User's deferred model integration:** do not modify Groq, Ollama, Qwen/Gemma, TTS/STT, memory, avatar physics, tool permissions or `.env`. This stage does **not** add persistent chat transcript history; it improves continuity of the existing session-only UI.

## Windows acceptance

Use a clean tracked branch and **preserve untracked user files** (including `.env.backup`, scripts, benchmarks). Follow settings backup instructions in [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md). Never use `git clean -fd` or `git reset --hard` to change branches.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-3-answer-history-scroll-continuity
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Manual acceptance scenarios:

1. Open **All Chat → Semua** with enough answers to scroll. Scroll toward the **middle/top**, receive an additional answer; viewport must **stay near the same reading position**, not jump to bottom.
2. Scroll to the **bottom** and receive new streaming text. The combined view should follow the latest lines. Repeat with a short history that initially had **no scrollbar**.
3. Switch **Semua → Single**. The selected page should remain selected; use `<`/`>` and return to Semua. Neither mode should show user questions or the Chat input.
4. Create enough mixed turns to exceed the 50-turn UI cap. A selected old reply should retain its page when still present; when removed, select the **nearest surviving** answer, not the newest unrelated one.
5. While browsing old answers, start voice recording or apply Chat Settings. The viewer should remain readable and not scroll to top. During mouse/keyboard scrolling, the auto-hide timer should not close the panel while actively interacting.
6. Resize repeatedly while in Semua, including dock/theme changes, to ensure the **C6.2.2 no-stripe fix** holds. Check C5.7 bubble, Chat composer draft, tool approval safety and Satou dark-minimal UI for regressions.

**Status:** GitHub implementation and source-level smoke assertions completed; **native Windows build, smoke run and real GUI tests for C6.3 remain pending**. The owner-confirmed C6.2.2 visual acceptance is recorded separately from the last older numeric smoke result (C5.5: 586/0).

## Next stage

After C6.3 Windows acceptance, prioritize any remaining concrete Chat/All Chat interactions (keyboard navigation, theme/DPI and failure states), then proceed to the separately authorized voice Mic bridge stage. Do **not** introduce network/cloud model routing changes without a separate decision.
