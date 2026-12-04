# C16 G23.3k — Capri Gesture Hold-to-Talk: Live Integration & Acceptance

Date: 2026-11-27
Branch: feature/c16-g23-3k-hold-to-talk-live-optin
Base: feature/c16-g23-3i-j-managed-session-consent
Status: **LIVE CODE COMMITTED, WINDOWS BUILD AND PHYSICAL ACCEPTANCE PENDING**

## Windows-verified starting baseline

Owner transcript verifies G23.3h: new lease 12/12 PASS,
previous exit bridge 11/11 PASS, offline QA 1139/1139 PASS,
legacy Mic 9/9 PASS, .NET build successful (old CS0649 warning),
avatar smoke 892/892 PASS. These are NOT G23.3k results.

## G23.3i–j integrated underneath

- The actual .NET CapriGestureProcess process manager mints a unique
  session per launched Python camera child; only OS-observed process
  termination retires the session. A disconnected stdout reader requests
  a cooperative stop and waits instead of releasing the process handle.
- AvatarForm emits bounded local gesture.session start/exit messages,
  forwarded by VisualVoiceFeed to the VoiceEngine event loop.
- VoiceEngine tracks a single parent-managed session and cancels only
  the matching gesture-owned recorder on child exit or GUI EOF/crash.
- New isolated regressions: 10 G23.3i and 7 G23.3j.

## G23.3k actual Hold-to-Talk flow

1. Capri Settings -> Gesture Control has Hold-to-Talk preference
   (default OFF) and exact selectable pose: pinky_only, ring_only,
   middle_only or thumb_only. Legacy JSON restores OFF and a safe
   default pose without rewriting or resetting other tuning.
2. Camera/desktop control still requires the original deliberate
   Start Gesture consent. When Hold-to-Talk was explicitly enabled,
   AvatarForm asks **a SECOND microphone consent**, default No,
   before it calls CapriGestureProcess.Start.
3. Only for that approved process does .NET place the selected
   allowlisted pose in its child environment. No owner token or audio
   is sent to the child.
4. G14 camera runtime recognizes the exact pose in both legacy and
   mapping modes. It supplies a safe no-hand frame to the existing
   desktop action gate while the selected pose is visible: cursor,
   scroll, click and drag cannot fire from the mic pose. A separate
   bounded edge detector emits only hold / release / cancel markers.
   Hold requires 300 ms continuous pose; release has 120 ms jitter
   grace; capture is capped at 20 seconds and cannot auto-restart
   until a different pose has been observed.
5. The trusted .NET parent watcher accepts these markers only while
   the matching process is current and mic consent was explicitly
   granted. It sends a separate bounded gesture.mic.signal JSON
   via AvatarForm's existing local stdio.
6. VisualVoiceFeed uses exact JSON grammar (version, request/session
   ID, action), no arbitrary text/image or microphone payload.
7. VoiceEngine verifies the managed session, explicit Mic permission,
   Capri identity, voice.ready, replay IDs and recorder phase before
   invoking its *existing* G23.3b single-owner recorder adapter.
   Only the VoiceEngine event loop opens/closes the real InputStream.
   Gesture release submits audio via the existing STT -> Capri flow
   after the minimum hold; short holds cancel. F9/ESC, GUI Mic,
   max duration, process exit and disconnect preserve owner isolation.
8. 15 G23.3k synthetic tests, extending QA to **1171**. Three new
   .NET preference smoke checks extend expected avatar smoke to **895**.

The new camera-to-voice transport contains only session ID, action,
consent flag on process start and chosen pose. Never microphone PCM,
camera frames, screen image, transcript, file contents or memory.
Existing privacy constraints for cloud companion responses still apply
to the normal voice response pipeline.

## Safety and limitations

- These commits have NOT been built/tested on the owner's Windows PC.
  Do not treat synthetic green counts as real microphone acceptance.
- Camera frame timing, G14 gesture recognition, WinForms native
  thread interactions, PortAudio, device contention, and UI behavior
  require physical owner testing. Behavior may be refined based on
  the resulting log; never silently enable microphone.
- The internal mic owner gate is fail-closed. A failed stop can retain
  ownership and block further capture until the process restarts.
- Hold-to-Talk only works with the managed Capri voice launch:
  `python main.py --voice --avatar`, not standalone desktop preview.
- A mic pose that is also assigned to an active mouse/scroll mapping
  cannot be started; select a pose with no physical action mapping.
- F12/STOP should cancel instead of submit. For normal speech
  submission, hold for >0.5s and release the chosen pose.

## One-command regression (NO camera/mic opened automatically)

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3k-hold-to-talk-live-optin
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3k_windows_acceptance.ps1
git status --short --branch
```

Expected, NOT YET VERIFIED:
- G23.3i 10/10; G23.3j 7/7; G23.3k 15/15
- fixed offline QA 1171/1171
- legacy GUI mic 9/9
- .NET build success (legacy CS0649 possible)
- desktop smoke 895/895

## Required manual Windows camera + microphone acceptance

1. Run `python main.py --voice --avatar` and select Capri.
2. Confirm manual F9 capture and Mic toolbar still start/submit normally.
3. Open Capri Settings > Gesture Control. Leave Hold-to-Talk OFF,
   Start Gesture normally: it must NOT start mic or ask for Mic consent.
4. Stop gesture. Enable Hold-to-Talk and choose an unused pose
   (e.g. pinky_only). Save preferences. Start Gesture and confirm
   the usual camera consent, then grant the separate mic consent.
   Rejecting this second permission must not open camera/mic.
5. When camera is ACTIVE, hold chosen pose >=300ms; expect voice
   phase=recording from the existing mic, with cursor/click/scroll
   stationary. Speak >0.5s. Release pose and expect transcription/
   Capri answer through existing voice bubble. A hold under 0.5s
   must cancel, not submit.
6. Repeat with camera preview minimized and hidden, and with
   left/right window orientation. Confirm no cursor jitter caused
   by microphone pose, and no extra microphone source.
7. While holding: press F9 then ESC (separate trials), click Mic
   toolbar, press F12, press gesture STOP and unplug webcam (if
   appropriate). Only the gesture-owned recording may cancel;
   manual F9 sessions must never be borrowed/stopped by these.
8. Rapid pose changes, no hand, microphone missing, microphone
   already busy, 20s capture cap, app close and UI crash must not
   leak an active recorder or cause unexpected submit.
9. Disable Hold-to-Talk, restart app, and verify camera/mic default
   OFF remains intact. Confirm private data is not in gesture IPC.

If Windows build or real-device acceptance fails, record the log and
treat the milestone as **not yet done**. Do not merge into the stable
branch until the owner confirms these checks.

## Windows QA corrective checkpoint — 2026-11-27

The owner executed scripts/g23_3k_windows_acceptance.ps1 on Windows.
Python syntax compileall passed. The first G23.3i test suite stopped at
9/10 with test_guard_register_and_revoke_exact_session: an invalid
wrong-session exit using request R2 had been prematurely marked as
consumed, so a later matching exit with R2 was incorrectly rejected.

Fix on this branch: ManagedGestureSessionGuard.handle now records
request IDs only when a matching start or exit actually commits a
session transition. The existing regression asserts that a rejected
wrong-session exit did not enter the replay set, then confirms the
matching exit can consume the ID and clear the session.

The original QA script aborted immediately on failure, so G23.3j,
G23.3k, offline QA, .NET build and desktop smoke were NOT executed
during that attempt. Run the entire script again; do not report the
remaining suites as passed or claim hardware acceptance yet.



## Owner Windows regression checkpoint — 2026-11-27 (verified)

After replay-ID hotfix `b075f47b`, the owner re-ran Windows acceptance
and provided the complete console output:

| Check | Owner result |
|---|---|
| Python compileall | PASS |
| G23.3i managed session | 10/10 PASS |
| G23.3j disconnect | 7/7 PASS |
| G23.3k Hold-to-Talk synthetic | 15/15 PASS |
| Legacy S15 mic bridge | 9/9 PASS |
| Fixed offline gesture QA | **1171/1171 PASS** |
| .NET 10 WinForms build | PASS (one pre-existing CS0649 warning) |
| Desktop smoke | **895/895 PASS** |

The offline QA explicitly reported camera OFF, cursor_moves 0, and cloud
OFF. This evidence confirms the automated Windows regression gates, NOT
a physical camera or audio-device acceptance. No new code change was
required after this successful run.

### Next required acceptance (real devices)

Run `.\Start-Capri-Full.cmd` from the repository root in the owner Windows session. This is the verified full-Capri launcher: it builds the desktop then runs `python main.py --voice --avatar --character capri`. The shorter `python main.py --voice --avatar` does not explicitly select Capri.
Verify manual F9 and the Capri mic button before enabling any gesture
mic preference. In Capri Settings -> Gesture Control, choose an unused
finger pose, save Hold-to-Talk ON and grant the second microphone
permission at session start. Test an unconsented launch first (must not
open mic), then an explicitly approved start.

For the consented launch, hold the selected finger pose for at least
300 ms, speak for over 0.5 seconds, release it, and verify transcription
and Capri reply through the existing bubble. Check that the cursor
does not move, click, drag, or scroll while the microphone pose is held.

Repeat tests for a short hold, F9 interruption, ESC, F12, STOP,
preview minimized, camera disconnect, close/restart, rapid gesture
switching, 20-second cap, and inability to open audio hardware.
Record only status, timings, phase labels and error names; never attach
raw microphone audio, frames or private chat content.

**Gate for milestone closure:** physical owner confirmation of correct
Hold-to-Talk start/submit/cancel, process disconnect cleanup, and F9
parity. Until then the code is integration-complete for this milestone
but NOT declared end-to-end stable or merged.
