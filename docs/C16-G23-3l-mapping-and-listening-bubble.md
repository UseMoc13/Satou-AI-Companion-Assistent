# C16 G23.3l — Mapped Capri Mic + Listening Bubble

Date: 2026-11-27
Branch: feature/c16-g23-3l-mapped-mic-bubble
Base: feature/c16-g23-3k-hold-to-talk-live-optin
Status: implemented and committed, **owner Windows QA / camera-mic acceptance pending**.

## Evidence and diagnosed root cause

Owner ran the G23.3k Windows QA successfully: G23.3i 10/10,
G23.3j 7/7, G23.3k 15/15, offline G9 1171/1171, legacy
mic 9/9, desktop smoke 895/895; .NET build PASS with existing CS0649.
Owner then tested with `Start-Capri-Full.cmd` and confirmed that
regular F9/Capri voice transcription, AI response and Supertonic TTS work.

The screenshot of Capri Settings -> Gesture Mapping showed
Shaka (shaka) -> Tahan mic Capri (capri_mic_hold), enabled,
Hold checked, Trigger unchecked, **Move cursor checked**.
That mapping never reached VoiceEngine because the G19.3
mapping profile intentionally blocked all enabled `capri_mic_hold`
actions. G23.3k independently watched the fallback mic pose chosen in
Gesture Control, not the pose assigned in Gesture Mapping.

The owner requested that the mapped Hold action work, Capri's
reply appear in its usual bubble, and that a voice recording show
"Sedang Mendengar..." with a timer in that bubble.

## G23.3l implementation

1. **One selected pose from mapping**: exactly one enabled
   `capri_mic_hold` rule, Hold-only, Trigger OFF, Move cursor OFF,
   is recognized as the effective mic pose for the next session.
   If there is no mic mapping, Gesture Control's fallback pose remains.
   Mic consent is STILL separate; editing/saving mappings cannot open
   camera, mic, cloud, desktop input or tools.
2. **Fail closed**: a mapped Mic row cannot be started without the
   original explicit camera gesture permission, saved Gesture Mic ON,
   and the separate per-session microphone consent. Two enabled Mic
   mappings, protected neutral pose, cursor movement, Trigger mode,
   keyboard slots, or unexpected action are rejected.
3. **Python profile isolation**: the authorized mapped mic row is
   validated and then converted into a disabled "none" rule before
   entering the existing G19 OS mouse dispatcher. The separate
   G23 microphone pose edge detector emits only bounded hold/release/
   cancel signals. This prevents double-action mouse click/scroll.
4. **Pose catalog**: selected Shaka and other non-protected
   G18 poses are recognized. Gesture Control lists them as fallback
   choices; when an active mapped Mic row exists, mapping overrides
   fallback. No protected Open Palm / no-hand / cursor-only mapping.
5. **Editor UX**: choosing an enabled "Tahan mic Capri" row
   automatically sets Hold ON, Trigger OFF, Move cursor OFF.
   The save prompt and preview explain consent. Only an explicit
   Save Mapping + Stop/Start changes the live session.
6. **Capri bubble**: VoiceEngine sends local, bounded and text-free
   `gesture.mic.state` status only after the recorder owner confirms
   started, ended, cancelled, or failed. The WinForms avatar uses
   the existing CapriAnswerBox review surface to show
   `Sedang Mendengar...` (text only, no additional bubble timer) while the owner-reported phase is
   `recording`. It closes when the recording phase ends or fails.
   After submission, `guiMicBubblePending` routes normal
   `voice.question` and AI responses through Capri's existing
   passive answer bubble; All Chat remains shared/authoritative.
   Manual F9 still uses the same recorder; no second InputStream.
7. **QA**: 12 new Python offline tests
   `tests/test_c16_g233l_mapped_mic_bubble.py`, total fixed G9
   target 1183/1183. Three new .NET smoke assertions for authorized
   Shaka mic, forbidden cursor/mode and legacy default-OFF extend
   desktop smoke to 898/898.

## Windows QA

Run all tests before trying the hardware:

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3l-mapped-mic-bubble
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3l_windows_acceptance.ps1
git status --short --branch
```

Expected (not yet owner-verified): G23.3i 10/10, G23.3j 7/7,
G23.3k 15/15, G23.3l 12/12; legacy mic 9/9; offline G9
1183/1183; .NET build success; avatar smoke 898/898.
Retain unknown untracked local files; do not stage backups.

## Physical acceptance — Shaka example

1. Close previous app and relaunch using `.\Start-Capri-Full.cmd`.
2. Capri -> Settings -> **Gesture Mapping**:
   select `🤙 Shaka`, action `Tahan mic Capri`.
   Enable the row. Confirm **Hold ON**, **Trigger OFF**,
   **Move cursor OFF** (the G23.3l editor enforces these).
   Click **SIMPAN MAPPING**.
3. Go to Capri -> **Gesture Control**:
   enable `Izinkan gesture Hold-to-Talk pada sesi berikutnya`,
   click `Simpan preferensi`. The pose dropdown on this page
   is a fallback when no active Mic mapping exists; Shaka mapping
   is now the effective mic pose.
4. Start Gesture. Confirm both the original camera/desktop-control
   approval and **the separate Mic approval**. Rejecting the mic
   approval must not open camera or microphone. Wait for status ACTIVE.
5. With Shaka clearly recognized in preview, hold for at least 300ms.
   The existing VoiceEngine should record and the Capri bubble should
   display `Sedang Mendengar...` (without a bubble timer); the existing three-button Mic toolbar shows recording duration without
   creating a second microphone device.
6. Speak more than 0.5s. Release Shaka. The bubble should stop the
   listening timer while the normal speech-to-text, Capri reply, and
   TTS continue; answer should appear in Capri answer bubble, not
   force open Chat/All Chat.
7. Verify F9 manual still works, no cursor movement from Shaka,
   brief pose blips, F12 and Stop cancels, window/preview minimized,
   device disconnect, restart, and no unsolicited microphone starts.

No webcam/audio-device execution was performed by the assistant.
The owner should only share sanitized status/phase/error logs, not
real microphone audio, screenshots containing private content,
conversation transcripts, camera frames or credentials.

## Closure gate

Do not merge or declare production-ready until Windows automated QA
and the owner physical Shaka / Hold-to-Talk acceptance both pass.


## Owner Windows QA checkpoint and corrective hotfix (2026-11-27)

Owner's PowerShell transcript `Pasted text(20261127-150334).txt`
confirmed all of the following:

- Python syntax: PASS
- G23.3i: 10/10 PASS; G23.3j: 7/7 PASS
- G23.3k: 15/15 PASS; G23.3l: 12/12 PASS
- Legacy S15 Mic bridge: 9/9 PASS
- G9 offline bundle: **1183/1183 PASS**; camera=OFF, cursor_moves=0, cloud=OFF
- Desktop .NET build: PASS (existing CS0649 and new CS0414)
- Desktop smoke: **FAILED** at historical G19.3a Mic assertion,
  before reaching the final 898/898 target

Root cause: the historical test expected an enabled
`capri_mic_hold` row with Trigger-only mode to remain a valid
*saved profile* but unsupported at runtime. G23.3l deliberately
requires enabled Mic mappings to be Hold-only, so this legacy
Trigger-only profile is now **invalid as well as unsupported**.
The smoke assertion was corrected to verify both outcomes, retaining
the fail-closed safety guarantee. New G23.3l smoke checks explicitly
verify that only Hold-only Shaka plus exact separate permission is
supported. No production authorization policy was weakened.

The new unused `gestureMicAwaitingAck` field, source of CS0414,
was removed along with its writes. Historical CS0649 remains.

**Post-hotfix Windows build and smoke are not yet owner-verified.**
Run the complete acceptance script once more before physical tests.


## G23.3l follow-up — no duplicate timer; G19.3b smoke hotfix

The owner clarified that the recording timer already exists on Capri's
three-button hover toolbar. The gesture listening bubble should ONLY show
`Sedang Mendengar...`, with no `mm:ss` display or independent ticking.
The avatar now renders a static listening message after owner-confirmed
recording start; the pre-existing toolbar remains the single timer.

A new owner Windows log `Pasted text(20261127-150643).txt` verified
G23.3l Python suites 10/10, 7/7, 15/15, 12/12; legacy Mic 9/9,
offline QA 1183/1183; .NET build PASS with only the pre-existing
CS0649 warning. Avatar smoke FAILED at historical G19.3b
`unsupported enabled action blocks Start`. That assertion attempted
to save an intentionally invalid legacy Trigger-only Mic row;
the stricter G23.3l save validation now rejects that row earlier.

The smoke case was changed to save a genuinely valid Hold-only
`capri_mic_hold` mapping and prove that the **unconsented**
TryBuildMappingSnapshot still fails closed. Thus the new case protects
the original safety guarantee without weakening the runtime gate.

**Windows revalidation after these edits is still pending.**
Run `powershell -ExecutionPolicy Bypass -File
.\scripts\g23_3l_windows_acceptance.ps1` and verify 1183/1183
offline tests, desktop build, and 898/898 avatar smoke before live mic.
