# S15-C6.5 — Interactive Capri Mic + small elapsed-time display

**Implementation branch:** `feature/s15-c6-5-mic-voice-bridge-timer`  
**Baseline:** `feature/s15-c6-4-chat-user-question-pairs` (owner reported successful UI operation)  
**Date:** 26 November 2026 (WIB)  
**Owner's added visual requirement:** While the microphone is **active**, show a **small recording elapsed timer immediately to the RIGHT of the Mic button**, matching Capri's Night City dock palette.

## State of implementation

This stage implements the requested **end-to-end local GUI Mic control** rather than another preview that merely mentions F9. It does not create a second recorder or synthesize OS keyboard presses.

### User-facing behavior

- Idle Capri hover bar remains **126×38 px**, with Chat, All Chat and Mic buttons. Mic is clickable when the existing Python voice listener is ready.
- An explicit Mic click sends a small, validated `voice.control` request over the **private inherited stdio pipe** already used for local text chat; it never injects F9 into Windows or accesses the microphone in C#.
- Python `VisualVoiceFeed` validates the exact JSON envelope, a `mic-...` correlation ID, `action="toggle"`, `character="capri"`, and rejects extra fields, other characters, malformed/oversized packets or unrelated commands. Its reader thread **only queues an event** to the authoritative `VoiceEngine` loop.
- In Python, the existing `VoiceEngine._handle("f9")` state machine performs the real start/stop. Clicking in IDLE starts recording, clicking again in RECORDING stops and processes it. In CONFIRMING, PROCESSING or SPEAKING the command is rejected as busy. The existing **F9/F8/F7/ESC** behavior, STT Whisper, Supertonic TTS, transcript confirmation and permission gates are unchanged.
- After the real Python listener starts, it publishes one `voice.ready`. Before this confirmation, the GUI button is fail-closed and advises using terminal F9. Python sends a bounded `voice.control.result` acknowledgment on success/failure and publishes **authoritative `voice.phase`** transitions as usual. Ready and control acknowledgments are protected from eviction by ordinary visual status updates in the bounded 16-packet queue. The UI never assumes success from a click.
- **Recording only:** toolbar temporarily widens from **126×38 → 178×38 px** and reveals a small **00:00** clock on the **right of Mic**. The clock uses Segoe UI 8pt, the dock's neon accent color, and increments using the monotonic Windows tick counter from the **confirmed recording phase** (not from request time). When recording ends, the timer disappears and the bar returns to 126×38. The active mic icon is highlighted. The user can click the Mic again to stop.
- For a recording **started by the GUI Mic button**, a configured recording-time Chat auto-open is **deferred until recording ends** so the toolbar timer remains visible during capture. Normal **keyboard F9 auto-open behavior is unchanged**. Active Settings, radial menus and explicit All Chat continue to take display priority, so the timer strip is not allowed to obscure those panels. After capture, existing Chat/All Chat and the rest of the voice flow continue normally.
- The toolbar remains near the avatar while recording even if the pointer moves away; its geometry remains constrained to the current monitor's work area via the existing `CapriChatPlacement.Hover`.
- The UI blocks repeated pending clicks **and ignores accidental second clicks within 650ms even after a fast acknowledgment**; Python independently rejects a replayed `mic-...` request ID. A response timeout never triggers an automatic retry. The Python owner validates readiness, character identity, pending transcripts/confirmation, and idle/recording state again before touching audio. If the mic device fails, the engine reports a bounded error and stays alive. Audio, API keys, transcripts, screen and tool data are **never included** in control packets or clock data.

### Files changed

**C#:**
- `apps/satou-desktop/CapriHoverBar.cs` — 4-column dynamic toolbar, small timer, active Mic chrome, 200ms UI refresh, automatic width restoration.
- `apps/satou-desktop/AvatarForm.cs` — Mic click, bounded IPC, readiness and ack handling, phase-driven timer, in-flight guard and GUI-Mic-specific auto-open deferral.
- `apps/satou-desktop/CapriMicTimerPolicy.cs` — pure 00:00 formatting, phase and width contract.
- `apps/satou-desktop/CapriMicControlPolicy.cs` — pure readiness/phase/identity/in-flight validation for GUI interaction.
- `apps/satou-desktop-smoke/Program.cs`, `Satou.Desktop.Smoke.csproj` — pure guard, timer and width assertions.

**Python:**
- `satou/desktop_bridge/voice_feed.py` — strictly validated `voice.control` / `voice.ready` / `voice.control.result` message handling and queue-only callback.
- `satou/cli.py` — binds the GUI mic callback to the existing VoiceEngine main event queue.
- `satou/voice/engine.py` — checks session identity, readiness, confirmation/worker phase, then invokes the **same** existing F9 handler; prevents event-loop crashes on microphone failure.
- `tests/test_s15_c6_5_mic_voice_bridge.py` — offline protocol validation, reader callback, error/ack guards, and F9 start/stop using mocked sounddevice operations.

## Architecture and permission boundaries

```text
Capri hover Mic click
   ↓ (private GUI stdout, 1 bounded JSONL request)
VisualVoiceFeed.validate_gui_voice_control
   ↓ queue only: gui_voice_control(id, toggle, same feed)
VoiceEngine main loop
   ↓ authoritative identity / readiness / phase / busy guard
same pre-existing F9 start/stop recorder
   ↓ Python voice.phase + voice.control.result
AvatarForm UI phase reducer
   ↓ confirmed recording only
CapriHoverBar timer (00:00 → 00:01 ...), Mic highlights
```

No local or remote socket is opened. No audio is transferred through the GUI pipe. A child UI can request recording only when the **original voice process** explicitly launched that child with its inherited stdio connection, the ready handshake has completed, the managed character is Capri, and the owner voice state accepts F9. The UI does not gain access to tools, approvals, personal memory or model routing.

## Windows acceptance (NOT YET COMPLETED)

Before switching, preserve all user untracked files, including local `.env.backup`, benchmark outputs, draft files, and private data. Do not run `git clean -fd`, `git reset --hard`, or upload `.env`. See [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md) for settings backup.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-5-mic-voice-bridge-timer

python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Open the Capri hover toolbar; **126px** wide, timer invisible when idle. If the voice runtime is not ready or the bridge is unavailable, clicking Mic does not start a new recorder and reports an appropriate local status.
2. Once F9 voice is ready, click **Mic once**. Verify Python reports the same recording as F9. Only after `voice.phase=recording`, a small **00:00** label appears just **to the right of the Mic icon**; wait 3+ seconds to verify it advances. No separate recorder, taskbar flashing, synthetic keyboard input or network action.
3. Click **Mic again**. The timer disappears and the bar returns to 126px; Python processes the recorded input using existing STT/confirmation rules. Audio quality is unchanged. If the sound input is too short, the same F9 minimum-duration rule still applies.
4. Record using the **F9 keyboard** instead of the UI. With hover visible, the timer must still follow the authoritative voice phase. End with F9; ESC during recording discards the audio and stops the timer. F8/F7 confirmation remains in terminal and cannot be sent by the GUI.
5. During recording try double-clicking Mic; the in-flight guard and 650ms debounce must prevent two start/stop commands for the same click burst. When Python is Processing/Speaking/Confirming, clicking must not start another recorder. While switching characters the button must be disabled. Verify errors never falsely start the timer.
6. Test **VoiceOpenMode=recording** from Chat Settings: a recording started through the GUI Mic should show the timer until capture ends; then Chat auto-open may proceed. Keyboard F9 retains the user's previous auto-open behavior.
7. Verify clock/readability and non-overlap near right/left monitor edges and the taskbar, with Capricorn and Cyberchip themes, DPI 100%/150% if available. Open Settings or All Chat while recording; existing active-panel priority still applies.
8. Recheck C5.7 bubble (spacing, text justify, tail and expand), C6.2.2 resize regression, C6.3 scrolling, C6.4 KAMU/CAPRI pairs and tool confirmation safety.

**Validation recorded on branch:** GitHub commits, static code/source inspection, offline Python tests **included but not yet executed here**, and Windows smoke assertions **added but not yet executed**. The latest numeric owner smoke recorded in this conversation is C6.3 = **603 checks / 0 failures**, which must **NOT** be attributed to C6.5. C6.4 was subsequently accepted by the owner for their observed UI flow.

## Recovery and continuation

If Mic behaves unexpectedly, **use F9 on the terminal** as the existing fully owned path, and switch to the accepted C6.4 branch without force-resetting owner work. This stage adds no preference keys or files, so the C5.7 visual-settings backup remains valid. After C6.5 acceptance, continue S15's mic busy/cancel behavior refinement, voice status presentation and deeper interaction tests as a separate milestone; the owner explicitly deferred model/Groq/Ollama changes.
