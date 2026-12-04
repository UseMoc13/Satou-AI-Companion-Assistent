# S11-C2 — Desktop companion chat & settings UI

**Status:** code committed; Windows/.NET build, new smoke and live GUI
acceptance pending. The owner has confirmed the sprite-based S11-B
visual and voice integration. S11-C1 persistence preview built and
ran but **the S11-C1 C# smoke failed** on malformed `mode` because
`InvalidDataException` was not caught. The failure is fixed in this
milestone; it must be retested on Windows.

## Current UX

- **Right-click the visible Satou avatar** to open its chat panel.
- **Type** a question and press **Enter** or **Kirim**. The answer
  appears inside the companion panel; chat stays in memory in this
  UI, not in a new GUI-side history file.
- **Settings** button (gear icon) opens a dedicated tabbed window.
- **−** and **+** buttons adjust the current visual height by 20 px.
- **Drag the little bottom-right resize grip on the avatar** for
  mouse-driven sizing; drag the body to move its desktop position.
- **⋯** button on chat panel opens the older avatar actions: Chibi
  and Full-size, reload sprites, anchor, Always on top, reset position.
- **Appearance** tab: choose chibi/full-size, adjust size, open the
  local model asset folder and reload custom sprite sheets.
  Current PNG format remains as documented in `AVATAR_SPRITES_S11_B.md`.
- **AI & Environment** tab: edit a **strict allowlist of non-secret
  keys**: `SATOU_MODEL_CHAT`, `SATOU_MODEL_FAST`,
  `SATOU_MODEL_VISION`, `SATOU_STT_MODEL`,
  `SATOU_TTS_BACKEND`, `SATOU_LLM_STREAMING`,
  `SATOU_VOICE_CONCISE` and `SATOU_NUM_CTX`.
  Models must be installed locally in Ollama separately.
  Edits are committed to project `.env` **only after clicking Save**
  and take effect on the **next restart**. Other `.env` lines
  are preserved without being displayed. Invalid keys and values
  are rejected; the GUI cannot edit cloud credentials, tool execute
  permissions, or screen/camera access flags.
- **Controls** tab shows current keyboard shortcuts. Remapping
  global F7/F8/F9 is **not yet supported** to avoid destabilizing
  the working terminal voice engine.

## Important runtime and security boundaries

- Text chat in this stage requires **`python main.py --voice --avatar`**.
  The independent `dotnet run --project ...` preview has no AI
  backend; its chat panel will indicate that text messaging is
  unavailable.
- GUI text is sent via the Windows child's inherited stdout as
  a `chat.submit` JSON Lines message. The Python visual bridge
  only allows `chat.submit`, 1–500 characters, validated ID and
  envelope, at most 2048 UTF-8 bytes.
- GUI sends no shell, tool, screenshot, cloud or permission requests.
  Text starting with `/` or `!` is **rejected**. The existing
  `Assistant.reply_stream` uses conservative local model routing
  and retains trusted clock/arithmetic answer paths.
- VoiceEngine accepts a GUI question **only while idle** and
  schedules it through the same turn queue used for mic audio.
  When processing voice/confirmation, GUI receives a busy error.
  GUI text does not require F8 because it was explicitly typed.
  A GUI question never authorizes tools: command execution still
  uses the original terminal permission flows.
- Python returns `chat.result` or `chat.error` (bounded display
  text) via the avatar's stdin. Voice phase events continue on
  that channel. The UI does not receive microphone audio, screen
  captures, API keys or unrestricted user memory.
- Closing the avatar leaves voice active. Closing the terminal
  voice process also closes its child avatar.
- The Settings panel updates `.env`, **not live Settings objects**,
  and never applies security knobs from the GUI.

## Windows test commands

Run in Satou's repository root, with .NET 10 and Python installed:

```powershell
git pull origin feature/s8-3-supertonic-local-backend

# C# regression: includes a retest of the S11-C1 invalid_mode crash
# and safe .env allowlist/secret-preservation scenarios:
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# Targeted new Python tests:
python -m unittest tests.test_gui_text_chat_s11c tests.test_voice_avatar_feed_s11 -v

# Entire previous regression suite:
python -m unittest discover -s tests -q

# Build new GUI classes: ChatPanel, SettingsForm, SafeEnvSettings:
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# Launch the voice-linked visual desktop companion:
python main.py --voice --avatar
```

**Do not run a second independent `dotnet run` window** while testing
chat connectivity; it would create a separate preview with no model.

## Live acceptance checklist

1. Right-click avatar and confirm ChatPanel opens. Type `Halo Satou`
   and press Enter: a local Ollama answer appears in the panel.
2. Try a normal factual/time question; see reply without extra voice
   playback. No duplicate turns or independent model reloads.
3. Press F9 for recording; submit a GUI question while recording:
   it should be rejected as busy. Complete the voice turn; chat
   works again while idle.
4. Type `/screen capture` and `!cloud halo`: the panel rejects
   these instead of executing tools or calling cloud. Existing
   F7/F8/F9 and TARGET/YA remain intact.
5. Test `−`, `+`, and drag the small bottom-right resize grip.
   Drag the body to move character. Close/restart; S11-C1
   preferences should still restore correctly.
6. Open Settings with gear. Switch Chibi/Full-size, open asset
   folders, reload custom sprites and confirm animations continue.
7. AI & Environment: change `SATOU_MODEL_CHAT` to another
   installed local Ollama model, Save, fully restart Python and
   confirm the new model is loaded. Restore your previous model
   afterward. Never publish your .env file or API keys.
8. Controls tab shows F7/F8/F9 but does not yet remap hotkeys.
   Verify no hotkey behavior changed.
9. Close chat window then reopen it; closing avatar should
   **not** close voice process. Ctrl+C in terminal should close
   the GUI child.
10. Compare CPU/working set of the GUI at idle, during typing
    and while TTS is playing. Record UI responsiveness and any
    focus/DPI issues or clipping on multiple monitors.

## Known limitations

- The GUI text panel sends chat text only; it cannot safely run
  desktop commands, network research, cloud overrides or protected
  settings. Those require independent permission-aware workflows.
- Text is local-only by default. Output is currently returned after
  the turn completes rather than streamed token-by-token to the panel.
- UI chat is available with `--voice --avatar` because the same
  VoiceEngine owns the single turn slot. A future dedicated
  `--desktop` mode could remove the microphone requirement.
- No global hotkey customization in this milestone. No arbitrary
  environment variable editor or API key input in the GUI.
- No automated Windows UI compilation or GDI/frame-time benchmark
  has run in the assistant environment; the owner must verify on
  the actual Windows 11 hardware before accepting this stage.

**Next:** after acceptance, review chat UX/focus and possibly
support `--desktop` for typed-only users, subtitle opt-in and
optional additional safe settings.
