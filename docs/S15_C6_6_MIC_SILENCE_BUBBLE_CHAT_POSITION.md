# S15-C6.6 — Mic silence auto-stop, Capri voice answer bubble, stable Chat position

**Implementation branch:** `feature/s15-c6-6-mic-silence-bubble-chat-position`  
**Base:** `feature/s15-c6-5-mic-voice-bridge-timer`  
**Date:** 26 November 2026 (WIB). This stage responds to owner observations of voice and panel behavior after C6.5.

## Owner requirements

1. Automatically stop Mic when quiet for several seconds.
2. Answers to questions recorded using the Capri hover **Mic button** should be presented in the already accepted **Capri speech bubble**, not by automatically opening the full Chat panel.
3. When Chat has been dragged toward the top of the screen, changes to speaking/processing/answer text must **not move it down**. Audit read-only All Chat for the same issue.

## Implementation

### A. GUI-Mic only: local silence stop

New pure `satou/voice/mic_silence_policy.py` evaluates simple **PCM16 local RMS energy** inside the existing 16kHz sounddevice callback. Voice content is not transferred to C# or to any new network endpoint. Its thresholds are:
- PCM RMS >= **460** is potentially speech; continuous energy for at least **0.18 seconds** is required before speech is considered present (avoids a solitary tap/click).
- Once speech has been detected, **3.0 seconds** below threshold triggers an automatic *submit/stop*.
- If **8.0 seconds** pass without any speech, the recording is *discarded without AI submission*. The original global `max_seconds` and 0.35s minimum recording length remain intact.
- Further voice activity resets the silence countdown. Both thresholds are fixed conservative defaults for this milestone; no user settings file is modified. A noisy microphone/ambient music may defeat a fixed RMS gate, so a hands-on quiet/noisy environment check is required.
- Only recordings **started using Capri's GUI Mic button** activate this rule. The preexisting **keyboard F9 recording remains manually controlled**. This guards against unexpectedly changing Satou voice and F9 workflows.
- The audio callback **never stops/closes the stream, invokes STT, executes tools or calls inference**. It queues a one-shot `mic_silence_timeout(policy, mode)` event. `VoiceEngine` verifies the event belongs to the *current* recording and runs the existing `_stop_recording(discard=...)` method from its single owning thread. ESC, F9 stop, double-click guard and pending confirmation work as before.

### B. Bubble replies to GUI Mic

`AvatarForm` tracks the actual GUI Mic session through recording, processing, transcription and speaking phases, and waits for a `voice.question` packet before considering a new answer eligible. The existing ChatPanel still owns all `KAMU / CAPRI` turns and publishes voice partials/final answers using `CapriAnswerChanged`. This stage does **not** add a second conversation history, a new audio player, or a new display backend.

- The GUI Mic's reply is shown via existing `CapriAnswerBox`, with the previously accepted C5.7 tail/expand/text spacing and current reveal preferences.
- **Auto-open Chat is suppressed for the GUI-Mic reply**, during both recording and speaking. This leaves the recording timer and the bubble visible. Explicitly opened Chat or All Chat still takes priority and hides the passive bubble as intended.
- New capture hides the previous bubble, rejects stale old-answer revival, and does not display the `Menyiapkan jawaban…` placeholder as if it were a real answer. Once an answer arrives the bubble displays it and retains normal hide/follow behavior.
- No-speech timeout must not revive a previous reply; a short idle grace clears a canceled/empty Mic state. On a new F9 keyboard recording, any stale GUI-Mic bubble state is cleared to preserve existing F9 auto-open semantics.
- The Python voice result/speech synthesis/voice confirmation route remains exactly the existing one; F7/F8 confirmation and tool permission rules are unchanged.

### C. Stable Chat vs All Chat location

The root cause in `ChatPanel.FitWindow()` was **bottom anchoring during adaptive height changes**. After the user moved Chat toward the top, any render triggered by `voice.phase`, partial reply streaming, or completed answers recalculated `Top = oldBottom - newHeight`. A taller/shorter answer would therefore translate the entire window.

- New `CapriChatReflowPolicy`: **Capri Chat preserves its current Top**, with existing monitor-work-area clamping, during automatic adaptive reflow. The user can still drag or manually resize it. Satou's legacy bottom-anchored behavior remains unchanged.
- **All Chat** keeps its established fixed-height read-only Single/Semua layout, current Top position and C6.3 scroll continuity. Its resize/repaint contract from C6.2.2 remains unchanged. No bubble geometry or visual dimensions were edited.

## Changed code / tests

- Python: `satou/voice/engine.py` plus new `satou/voice/mic_silence_policy.py` and offline tests `tests/test_s15_c6_6_mic_silence.py`.
- Desktop: `apps/satou-desktop/AvatarForm.cs`, `ChatPanel.cs`, new `CapriChatReflowPolicy.cs` and `CapriMicReplyPolicy.cs`.
- Desktop smoke: `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` and `Program.cs` with state/placement assertions.
- This document, S15 stage roadmap and `PROJECT_STATUS.md`.

## Windows acceptance and safe recovery

Preserve local untracked files including `.env.backup`, benchmarks, private settings and generated data. Do **not** run `git clean -fd`, `git reset --hard`, or overwrite user settings. C5.7 recovery details: [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-6-mic-silence-bubble-chat-position

python -m unittest discover -s tests -p "test_s15_c6_6_mic_silence.py" -v
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Click **Mic** in hover toolbar; speak clearly for ~2 seconds, then remain quiet for ~3 seconds. Recording should stop by itself, timer disappears, and Python begins STT/response (no second recorder). Speak again **before** the silence cutoff to confirm the timer resets.
2. Start Mic but say **nothing for ~8 seconds**. Mic should exit to idle without sending an empty question to AI or resurrecting old bubble content. Test ambient fans/noise if available; note this is an RMS gate, not a neural VAD.
3. After actual GUI Mic response, **CAPRI's bubble** should show the generated voice reply near the avatar, following C5.7 layout/tails, and not force open full Chat. The **KAMU question and CAPRI answer** must still be recorded in existing Chat/All Chat history.
4. Manually open Chat or All Chat during playback. They take priority over bubble and show the same history; closing returns to normal auto-hide behavior.
5. Start capture using keyboard **F9** and stop manually with F9/ESC: verify the existing manual/confirmation behavior and Chat auto-open preference remain unchanged.
6. Drag **Chat to the top of the monitor**. Trigger recording, processing, streaming speaking and idle updates, with both short/long answers. Its top edge should stay in place. Then manually resize/drag; these gestures must still work.
7. Open **All Chat Single**, drag/resize, then toggle **Semua** with many long Q/A pairs and scroll history while receiving new replies. It must **not jump downward**, lose scroll context, or reintroduce the old C6.2.2 striped border artifact.
8. Confirm theme Capricorn/Cyberchip, DPI changes, Bubble latest-paragraph/expand and small Mic timer remain visually stable. Verify no unauthorized tool actions, internet requests, settings or model changes.

**Validation status:** source changes and deterministic smoke/offline test cases are committed in GitHub. Native Windows build, runtime Python tests, actual microphone hardware/audio and manual UI acceptance **have not been executed here**. Prior user acceptance of C6.4 and C6.2.2 is preserved; do not attribute prior numeric smoke results to this branch.

## Next stage

After Windows acceptance, consider a setting for user-adjustable silence delay / microphone threshold, speech/noise calibration, an optional cancel action in the toolbar, and incremental C6.6 error/DPI QA. Any Groq/Ollama/model changes remain explicitly deferred.
