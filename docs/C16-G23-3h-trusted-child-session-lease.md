# C16 G23.3h — Trusted Parent Child Session Lease

Date: 2026-11-27
Branch: feature/c16-g23-3h-trusted-child-session-lease
Base: feature/c16-g23-3g-gesture-runtime-exit-bridge
Status: committed, owner Windows tests pending; NO live gesture microphone activation.

## Verified Windows baseline for G23.3g

The uploaded owner console transcript confirms:
- G23.3g exit bridge 11/11 PASS.
- G23.3f owner interrupts 10/10 PASS.
- Fixed offline QA 1127/1127 PASS (camera OFF, cursor movement 0, cloud OFF).
- Legacy GUI mic bridge 9/9 PASS.
- .NET desktop build PASS, existing SettingsForm CS0649 warning.
- Desktop smoke 892 checks, zero failures.

## G23.3h changes

`satou/control/gesture_mic_child_lease_g233h.py` implements
`TrustedGestureChildLease` for an authoritative parent to bind a
locally generated 32-hex session ID to a single in-memory subprocess
handle. The child process cannot choose a session from its stdout.
The lease refuses another process until the first confirmed termination.

Only the **exact same process object** may complete the lease, and
the caller must assert a confirmed termination. The resulting
`ChildExitEvent(session_id, reason)` is emitted once. A trusted
in-process G14 result can be translated to `f12`,
`camera_disconnected`, `camera_stopped` or
`bridge_disconnected`; otherwise the outcome conservatively becomes
`bridge_disconnected`. Old-process completions cannot end a newer lease.
The synthetic tests cover invalid IDs, duplicate binding,
wrong-process completions, unconfirmed exits, F12, camera failure,
hard-kill recovery and stale old-child events.

## Important trust boundary

This module is a **parent-side lease abstraction**, not the live parent.
It does NOT discover, launch, kill or wait for a subprocess. It does not
read stdout, access the camera or microphone, or enqueue the event on
VoiceEngine. A caller MUST NOT invoke `abandon` until OS-level
termination has actually been confirmed, as `abandon` itself cannot
prove termination. Untrusted stdout text never establishes process
identity, authorization, or mic ownership.

No existing Capri UI, voice settings, process launch path, F9 handler,
or camera worker has been changed. Hold-to-Talk remains OFF.

## Remaining production integration

1. Identify and instrument the *real* trusted process manager responsible
   for the Capri gesture child in .NET and/or Python.
2. Bind its process handle to a local owner session and require genuine
   process termination evidence before emitting cleanup.
3. Associate the voice owner lease with that exact parent-held session.
4. Queue authenticated exit notifications to the VoiceEngine owner
   loop without exposing the private capability key to untrusted
   stdout/IPC. Handle hard process loss safely.
5. Add explicit separate gesture/mic consent and Capri Settings controls,
   default OFF. Implement safe revocation during recording.
6. Test physical webcam, microphone, F9, F12, GUI mic and disconnect.

## Owner Windows verification

```powershell
git fetch origin
git switch --track origin/feature/c16-g23-3h-trusted-child-session-lease
python -m unittest discover -s tests -p "test_c16_g233h_trusted_child_lease.py" -v
python -m unittest discover -s tests -p "test_c16_g233g_runtime_exit_bridge.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
python -m unittest discover -s tests -p "test_s15_c6_5_mic_voice_bridge.py" -v
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
git status --short --branch
```

Targets: new G23.3h 12/12; prior G23.3g 11/11; offline QA
1139/1139; legacy mic 9/9; desktop smoke 892/892.
No results have been observed yet on the owner's machine for G23.3h.
Do not stage untracked local backups or workspace artifacts.
