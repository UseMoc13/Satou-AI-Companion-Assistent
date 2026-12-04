# S11-A — Optional voice phase → WinForms avatar feed

**Status:** implementation committed; **Windows acceptance tests pending**.
This stage implements **one-way phase visualization**, not desktop control,
transcript display, chat entry, a new microphone system, or extra permissions.

## User outcome

When the owner explicitly starts:

```powershell
python main.py --voice --avatar
```

the existing **terminal VoiceEngine stays authoritative**:
- F9 record / stop, F8 confirm, F7 edit in terminal, Esc cancel,
  Ctrl+C exit stay unchanged.
- `VoiceEngine.phase` changes to `idle`, `recording`,
  `processing`, `confirming` and `speaking` are observed by a
  best-effort callback (only when `--avatar` is used).
- A new small WinForms avatar process receives **status-only JSONL**
  on stdin. The avatar changes eye colour, speaking mouth and short
  label. Existing wheel resize, drag and Chibi/Full preview menus work.
- When voice exits, the GUI receives EOF and should close. If the GUI
  closes earlier, the terminal voice remains alive.
- The old independent `dotnet run --project ...` preview stays
  available and still uses the separate tool-free Python preview
  bridge. It is **not** the voice-linked mode.

### First-time Windows commands

From the Satou repository root with .NET 10 already installed:

```powershell
git pull origin feature/s8-3-supertonic-local-backend
python -m unittest tests.test_voice_avatar_feed_s11 tests.test_desktop_bridge_s10_6 tests.test_voice -v
python -m unittest discover -s tests -q

# Build the native UI before launching the voice-linked mode:
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# New optional entry point:
python main.py --voice --avatar
```

**Do not run `dotnet run ...` simultaneously** for this voice-linked
test; that launches a separate standalone preview window.

### Acceptance checklist (live, not just unit tests)

1. Start terminal voice with `--avatar`: a chibi placeholder appears
   after warmup, initially in **idle**.
2. F9 starts microphone: avatar indicator changes to **REC**.
3. F9 stops recording: avatar changes to **Thinking**.
4. When transcription needs confirmation, avatar shows **F8?**;
   F7 still edits in terminal, F8 confirms, Esc cancels.
5. During TTS output, avatar displays **Speaking** and opens mouth;
   on completion it returns to **idle**.
6. Change chibi size with wheel, switch Full preview and reposition
   without losing voice context or changing audio latency significantly.
7. Close the avatar window **mid-conversation**: microphone/TTS and
   F7/F8/F9 continue working. Avatar is optional.
8. Ctrl+C closes the voice process and its owned avatar; verify
   there is no orphaned GUI process. Re-run `python main.py --voice`
   to confirm the previous headless mode works as before.
9. Simulate missing GUI by removing/renaming only the locally built
   DLL (not source files), or by testing a clean checkout without
   building: `--avatar` should log a fallback notice and retain
   working terminal voice.
10. If a model/STT/TTS error occurs, the voice terminal must still
    handle it as before; GUI must never approve or run any tool.

### Implementation map

- `satou/desktop_bridge/voice_feed.py`: an explicit launcher for the
  prebuilt local `Satou.Desktop.dll`, bounded `queue.Queue` and
  asynchronous writer. **No network listener**, no saved IPC key,
  no transcript or audio on the wire; it does not read GUI input.
- `satou/voice/engine.py`: optional phase callback; exceptions in
  the callback are ignored so the original voice engine remains
  operational.
- `satou/cli.py`: `--avatar` can only accompany `--voice`.
- `apps/satou-desktop/AvatarForm.cs`: when spawned with
  `SATOU_VISUAL_EVENTS_STDIN=1`, consume only `voice.phase` JSONL
  and update presentation. This flag does not grant any permission.
- `tests/test_voice_avatar_feed_s11.py`: tests for phase observer,
  broken GUI isolation, bounded queue, stale/invalid state rejection,
  and absence of transcript/tool commands.

**Lifecycle limitation:** the WinForms frontend is launched from an
existing compiled **Debug** DLL. A later packaging milestone will use
configurable Release artifacts and a signed launcher. The observer
reports **phase**, not word-level lip sync. Cancellation may remain
`processing` until the worker ends; precise cancellation/animation
sync is a later milestone.

## Safety requirements

- The GUI is an optional **display-only child process**. Its
  standard output is discarded and it cannot modify Python's
  approval state.
- F8 transcript confirmation is **not** a tool grant.
  TARGET/YA approvals remain separate and unchanged.
- Never pass transcript text, chat history, screenshots, secrets,
  memory, microphone PCM or model outputs through this visual feed.
- The chibi character is still original generated placeholder
  geometry, not a copied Capri sprite.
- Any future GUI-initiated controls must use a separate authenticated
  and tightly scoped permission protocol with its own tests.

## What to report after Windows testing

- New unit test count, full suite count and skipped tests.
- `dotnet build` errors/warnings or success.
- Whether each `idle/recording/processing/confirming/speaking`
  transition appears in the GUI, and whether ESC/close/Ctrl+C work.
- Comparison of CPU/RAM and voice latency with `--avatar` on/off
  (measure; do not assume no overhead).
