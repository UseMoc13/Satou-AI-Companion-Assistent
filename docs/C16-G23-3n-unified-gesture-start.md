# C16 G23.3n — Unified Gesture Start, Exact Pose Fallback, Compact Listening Bubble

Date: 2026-11-27
Branch: feature/c16-g23-3n-unified-start-pose-bubble
Base: feature/c16-g23-3m-gesture-control-single-source
Status: committed; Windows automated QA and physical pose acceptance pending.

## Owner request and evidence

Owner screenshots show a separate "Izin microphone gesture" Yes/No popup
after the existing Start Gesture confirmation, and an oversized listening
bubble. Owner confirmed pinky-only gesture starts Mic while other selected
poses do not. The owner asked for just ONE detailed Start confirmation,
no additional timer, and a smaller "Sedang Mendengar..." bubble.

The previous G23.3m regression log showed Python G9 1189/1189 and
desktop .NET build PASS. Its avatar smoke initially had a duplicate
legacyMicRaw variable compile error, fixed on the G23.3m branch; do not
claim post-hotfix smoke or physical microphone tests passed without
owner verification.

## Changes

### G23.3n single Start consent

The existing CapriGestureConsentDialog used by both Settings Start and
Chat slash Start now has an expanded plain-language summary covering:
camera preview, desktop mouse control, session duration, selected
Hold-to-Talk Mic pose, hold to record, release to submit, and F12/STOP.

When Gesture Control -> Hold-to-Talk is ON, the button explicitly says
**MULAI + MIC**. Clicking it grants the displayed camera/desktop/Mic
permissions for this one session only; BATAL starts nothing. The former
secondary MessageBox microphone confirmation is removed. With Hold-to-Talk
OFF, the popup explicitly states Mic OFF and retains the MULAI button.

Saving preferences still never launches camera/Mic, and the existing
G20.2 human-clicked confirmation and process token remain mandatory.
No silent or background microphone permission is introduced.

### Compact listening bubble

The existing CapriAnswerBox has an ApplyGestureListening method that
forces compact sizing; only "Sedang Mendengar..." is displayed.
The separate expanded ApplyVoiceReview path for transcription review
and normal Capri AI answer bubble remains unchanged.
The existing three-button toolbar continues to show the recording timer.
NO extra timer is added to the bubble.

### Exact mic pose independent from pointer deadzone

The camera runtime still uses the G14 palm thumb deadzone for safe mouse
input. Independently, the mic detector checks the original raw
classify_fingers pattern, using G18 exact pose recognition, alongside
the tuned G14 classification. An exact raw pose may override the
tuned pose ONLY when their difference is the known single-thumb-fold
alias (e.g. shaka -> pinky_only, thumb_index -> index_only,
ily -> horns). Unknown/conflicting patterns are NOT promoted into
microphone permission, and 300ms hold is still required.

A privacy-safe sampled diagnostic every 2 seconds emits
`[C16-G23MIC] pose selected=<label> observed=<label>`
only during an explicitly consented mic camera session. It contains
no hand landmarks, images, audio, transcripts, files or cloud requests.
The status still requires the same managed session, consent and
VoiceEngine owner-loop checks before Mic can open.

Seven new synthetic tests cover permitted thumb-fold aliases,
nonmatching poses and malformed labels. Offline QA target 1196.
Two desktop smoke checks for Start consent and compact listening API
bring the avatar smoke expected count to 902.

## Owner Windows QA (camera and microphone remain OFF during script)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3n-unified-start-pose-bubble
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3n_windows_acceptance.ps1
git status --short --branch
```

Expected, not verified yet: G23.3n 7/7, offline QA
1196/1196; legacy mic 9/9; .NET desktop build PASS;
avatar smoke 902/902. Any test failure blocks physical acceptance.

## Physical acceptance

1. Close any existing Capri instances. Start with
   `.\Start-Capri-Full.cmd`. Manual F9 must still function.
2. Settings > Gesture Control: select Hold-to-Talk ON and choose
   Shaka. Save preferences. Start Gesture.
3. The ONE popup must mention camera, mouse, Mic AKTIF,
   Shaka and hold/release behavior; click MULAI + MIC.
   There must NOT be a second microphone permission popup.
4. Camera ACTIVE: hold Shaka >=300ms. Expect
   `[C16-G23MIC] pose selected=shaka observed=shaka` and then
   `[C16-G23MIC] hold`. VoiceEngine owns the mic; the Capri
   listening bubble is narrow and text-only. The existing
   toolbar timer continues to work.
5. Speak >0.5s, release Shaka. Expect release, STT and
   Capri normal response in the standard answer bubble.
6. Repeat with ring_only, middle_only, thumb_only and pinky_only,
   each time stopping/restarting camera and saving the new pose.
   If a pose does not trigger, copy only selected/observed labels,
   hold/release events and error names. The diagnostics are
   intentionally throttled and do not include camera frames.
7. Set Hold-to-Talk OFF, restart camera: one popup says Mic OFF,
   mouse gesture still works and Mic cannot be started by pose.
8. Test ESC, F12, stop, preview minimized, fail-close and
   manual F9 isolation without submitting cancelled audio.

No native Windows tests or physical camera/mic have been run by the
assistant. A green synthetic suite cannot prove real pose recognition.


## Owner Windows QA failure and corrective checkpoint — 2026-11-27

The owner ran `scripts/g23_3n_windows_acceptance.ps1` and reported
all individual G23.3i–G23.3n Python suites passing, legacy Mic 9/9 PASS,
full offline QA **1196/1196 PASS** (camera OFF, cursor moves zero,
cloud OFF), and production desktop .NET build PASS with only the
historical SettingsForm.cs CS0649 warning.

Desktop smoke compilation FAILED at `Program.cs:5602` with CS0246:
`CapriAnswerBox` could not be found. This was a newly added smoke
assertion that incorrectly referenced a production-only WinForms class.
The smoke project intentionally compiles just the pure, independent
Capri UI policy sources and does not include CapriAnswerBox.cs.

Hotfix `dd391c64` replaces the inaccessible reflection assertion
with a pure `CapriAnswerBubblePolicy.Measure` check verifying that
`Sedang Mendengar...` fits the compact bubble dimensions without
overflow, while also confirming the default Start dialog says Mic OFF.
The actual production `CapriAnswerBox.ApplyGestureListening` remains
part of the desktop project, which already built successfully.

This changes tests only and does **not** alter camera pose recognition,
microphone consent, owner authority, popup Start behavior, or bubble UI.

**Post-hotfix avatar smoke is pending owner Windows revalidation.**
Suggested quick verification:
```powershell
git fetch origin
git pull --ff-only
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```
Expected: 902/902 checks, 0 failures. Only after this succeeds,
continue the physical camera/pose tests.
