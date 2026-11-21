# Satou S11-C2 — UI refinement & text chat pipe hotfix (2026-11-21)

**Status: committed, owner Windows verification pending.** This patch fixes a
runtime traceback and refines the desktop interaction, without changing
Whisper, Supertonic, Ollama model weights or tool approval logic.

## User-reported issues and changes

| Owner observation | Root cause / change |
| --- | --- |
| GUI chat hangs at "Memproses pertanyaan..." while voice works | Python visual feed writer thread crashed: _write_loop lacked the self argument; restored and added a real pipe writer regression |
| Settings labels almost invisible | Replaced mixed light/dark control colors with explicit dark page/text/input styling |
| Size handle beside chibi is unwanted | Removed the floating circular grip and drag-to-resize logic from the avatar window |
| Wants a volume-style size control | Added minus / horizontal TrackBar / plus with pixel value in the chat panel and Appearance Settings |
| Wants a minimal right-click chat UI | Compact dark panel with typed question, one Q&A visible at a time, previous/next arrows, Show All and Settings |
| Needs more settings | Added AI Models, Voice, Runtime, Appearance, Controls tabs; safe, non-secret local .env options only |
| Canceling text chat could leave UI waiting | Backend now sends a chat.error cancellation response; UI watchdog also prevents an indefinite spinner |

## Desktop UI behavior

1. **Right-click the avatar** → Satou panel.
2. **Type a question** → Enter or Kirim. Model chat returns a
   single answer. "Kamu" and "Satou" appear in one Q/A page.
3. **‹ / ›** → previous/next question and answer. **Show All** →
   expanded temporary list of typed GUI conversations; **1 Chat**
   returns to the paged view. Maximum 50 pairs in GUI memory.
4. **− / slider / +** → resize current chibi/full-size asset from the
   compact chat panel. The same slider appears in **Settings > Appearance**.
5. **Gear** → Settings. **⋯** → older avatar context actions such as
   switch mode, move anchor, reload sprites, Always on Top, reset position.
6. Avatar body drag still moves it; the separate floating resize-grip
   beside chibi no longer appears.
7. **Appearance** includes skin profile mode chibi/full, resizable height,
   anchor, Always on Top, reset position and local sprite folder/reload.
   Importing *multiple arbitrary skins* through a file picker is a
   separate future milestone; the existing manifest format still works.
8. **AI Models** includes CHAT / FAST / VISION / EMBED and language.
   **Voice** includes STT model, beam, language mode, TTS backend,
   Supertonic F1–F5 voice style, language mode, volume gain,
   speed/steps/live stream, Piper speed, concise/max tokens.
   **Runtime** includes context window, max tokens, Ollama keep-alive,
   preloading, streaming, TTS chunk size and profiling.
   **Controls** shows voice hotkeys and privacy boundaries.
   Global F7/F8/F9 remapping is not implemented here.

## Privacy/security boundaries

- The GUI's typed input is validated as a normal question (at most 500
  characters, no explicit slash commands, no cloud-route overrides).
- Python VoiceEngine still owns turn scheduling. Questions sent during
  recording/confirming/processing are rejected as busy, not queued
  behind an unseen microphone turn.
- GUI cannot run tools, approve desktop actions, read screenshots,
  access microphone audio or change cloud/tool permissions.
- Only strictly allowlisted non-secret .env keys are editable; existing
  secret lines remain in the file but are not displayed in Settings.
  Changes take effect after fully restarting the Python process.
- Show All is an **ephemeral GUI log** of typed questions and answers
  from the current app session, not the persistent memory DB nor a
  transcript of prior voice sessions. No automatic chat-log file is
  written by the GUI.

## Windows acceptance — run from Satou project root

~~~powershell
git pull origin feature/s8-3-supertonic-local-backend

# Actual Python writer/reader round-trip and GUI chat interruption tests
python -m unittest tests.test_gui_text_chat_s11c -v

# .NET config and preference smoke (also checks invalid values/permission denial)
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# Existing regressions
python -m unittest discover -s tests -q

# Rebuild all new WinForms classes
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# Start the real (terminal-owned) companion
python main.py --voice --avatar
~~~

**Live checks:**

1. Terminal no longer reports _write_loop missing self.
2. F9 recording/confirmation and speaking update sprite animations.
3. Right-click GUI: type "Halo Satou", submit. An answer appears; the
   send field becomes available again. If no backend answer appears,
   a 120-second UI watchdog reports a connection issue (does not
   execute tools or auto-restart the backend).
4. Type a second question. Use previous/next to see exactly one Q/A
   at a time. Show All displays the bounded session history.
5. Test minus, plus and slider. Confirm floating grip near chibi is gone.
6. Settings headings, tab labels and help text remain clearly visible
   in all five dark tabs, including AI Models/Voice/Runtime after scrolling.
   Try changing Supertonic voice F1–F5, then restart and verify.
7. Update only a safe setting like SATOU_NUM_CTX in Settings and Save;
   fully restart Satou and confirm the value. Do not share your .env.
8. Verify forbidden tool/cloud permission keys cannot be edited in GUI.
9. Press Esc while a typed question is still processing: GUI should
   report cancellation and return to a usable input state.
10. Close the chat panel or avatar separately; terminal voice remains
    available when GUI closes, and Ctrl+C cleans up owned avatar.

**Important:** The owner-reported log confirms the *previous* WinForms
build and Python tests were healthy except for the writer crash and
visual issues. **The new UI code has not yet been built/run on the
owner's Windows machine.** Do not mark this hotfix accepted until the
new Windows commands and live tests pass. A RequestsDependencyWarning
seen in earlier logs is a separate dependency-version warning, not
the writer-thread crash.
