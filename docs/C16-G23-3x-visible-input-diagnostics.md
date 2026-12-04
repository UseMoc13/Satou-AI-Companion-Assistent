# C16 G23.3x — Visible live input diagnostics (no new mouse behavior)

Date: 2026-11-28
Branch: feature/c16-g23-3x-visible-input-diagnostics
Base: feature/c16-g23-3w-live-input-decision-audit
Status: committed, Windows .NET/QA and physical gesture acceptance PENDING

## Owner evidence

Owner uploaded `Pasted text(20261127-172823).txt` plus Settings
screenshot `image(20261127-172555).png`.

Windows G23.3w results (VERIFIED BY OWNER):
- New G23.3w Python tests: **10/10 PASS**
- G9 full offline gesture QA: **1272/1272 PASS**, no camera, OS mouse
  movement or cloud used by tests.
- S15 voice bridge: 9/9 PASS
- .NET desktop build PASS with the long-standing CS0649 warning.
- Avatar smoke: **902/902 PASS**.
- Voice + Capri full launcher started normally and loaded models.
- Real screenshot: `ACTIVE · MAPPING G19.3 mouse/scroll`;
  FPS 19, inference 19ms, camera 66ms, frame drops 390.
  No `Pose= / Map= / Gate= / R= / Moves=` is VISIBLE in the
  shown viewport. This does NOT establish whether the Python
  child emitted the diagnostic or whether the WinForms label
  clipped it; do not infer an input rejection without the data.
- Reported failure remains: Camera ACTIVE while gestures cannot
  move/click in other apps including Discord in some window states.

## Confirmed UI visibility defect in G23.3w

The Python runtime already emits one allowlisted G23.3w gate pulse
per 1.5s *after* a gate decision.
CapriGestureProcess previously appended the result at the VERY END
of its already-long Status property:
`ACTIVE ... + FPS/camera/frame-drop + rate + MIC + app + input`.
The SettingsForm display consumed that entire status in a
`TextLine(..., 40, true)` (a short fixed-height label).
Consequently, gate evidence could be outside the visible
text area even while being parsed correctly.

G23.3x separates the input gate into:
- `CapriGestureProcess.InputDiagnostic`, read-only local status;
- a dedicated 68px input diagnostic label positioned DIRECTLY
  under the Start/Stop buttons, *before* lengthy camera metrics;
- a new `onGestureInputDiagnostic` optional Settings callback
  wired to the existing trusted gestureProcess in AvatarForm;
- the pre-existing 450ms WinForms Settings timer updates this label,
  with no camera start or OS input;
- the original concise session/camera metrics retain their own label;
- status snapshot timestamps distinguish no gate decisions for
  >5 seconds from an ordinary `Gate=blocked` / `Gate=rearm`.

The existing live gate pulse is strictly bound to fixed pose names
and allowlisted mapping/outcome enums; raw stdout, camera frames,
cursor positions, app/window titles, file content, microphone audio,
transcripts and identities are NEVER copied into this UI. This
does not alter consent, mapping, retry/fallback, session length,
F12, STOP, mic ownership, bubble size or permissions.

## Reading the new INPUT LIVE line

Expected example when a mapped pose can move:
`INPUT LIVE | Pose=index_only Map=move Gate=moving R=1/0 Moves=12`

- Pose: the gesture actually classified by G19 mapping gate.
- Map: session's enabled/disabled action for that pose.
- Gate: decision outcome (rearm, tracking, disabled, blocked,
  moving, dwell, no_hand, other).
- R: the gate's ready bit and external handoff rearm bit.
- Moves: count of accepted gesture cursor movement operations
  in this session.

Interpret differences:
1. `INPUT · Menunggu data pose dan gate`: gate not yet sent
   any sampled decision (initializing / prearm / blocked
   before gate tick). Do not claim Windows rejected input.
2. `INPUT · Tidak ada keputusan gate baru (>5 detik)`:
   gate telemetry is stale. Camera could be in handoff/prearm,
   frames might be blocked or another path is stalled; inspect
   other bounded status signals and measured FPS.
3. `Gate=no_hand`: hand or pose not detected consistently.
4. `Map=off` or `Gate=disabled`: saved session mapping disables
   that pose; do NOT auto-enable or silently replace it.
5. `Gate=rearm R=0/1`: neutral/hand-off rearm not complete.
6. `Gate=tracking`: tracking-frame gap may reset gate;
   use frame-drop evidence before tuning camera/pacing.
7. `Gate=blocked`: Windows output refusal or manual pointer
   takeover was detected. Keep camera consent and guardrails.
8. `Map=move Gate=moving Moves=n`: request passed mapping gate.
   If cursor still does not move while Moves grows, next
   investigate a read-only OS cursor-position vs destination
   comparison and ClipCursor region. Do not bypass Windows
   integrity, input desktop, secure desktop, or app capture.

## Windows QA

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3x-visible-input-diagnostics
powershell -ExecutionPolicy Bypass -File .\scripts\g23_3x_windows_acceptance.ps1
```

Expected, not yet verified:
- New Python suite G23.3w 10/10; full offline G9 1272/1272;
- Legacy mic 9/9;
- .NET production build PASS;
- Avatar smoke **903/903** including a new offline, camera-OFF
  assertion verifying the independent InputDiagnostic property.

Launch `.\Start-Capri-Full.cmd` only after automated checks.
Start Gesture with the one explicit camera/mic permission dialog.
With Capri Settings open, compare ONE known working cursor pose in
Notepad versus Discord/other app in comparable non-fullscreen modes.
Share ONLY `INPUT LIVE | Pose=... Map=... Gate=... R=... Moves=...`
and `ACTIVE/OFF` plus whether the cursor physically moved or
click worked. For stale telemetry share the exact fixed input label.
Do not share windows with private content, camera frames, screen
captures of messages, microphone recordings or transcripts.

### Limits

This increment fixes missing VISIBLE evidence, not yet the underlying
hardware-specific cross-app input acceptance.
G23.3v mouse/camera safeguards remain. Do not merge into main until
Windows QA and owner physical comparison confirms correctness.

Shaka PTT: user-confirmed NOT WORKING, permanently deferred;
no Shaka changes or retests.
