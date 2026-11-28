# C16 G24.1 — First local Capri gesture action bridge

Date: 2026-11-28
Branch: `feature/c16-g24-1-safe-capri-local-action-bridge`
Base: `feature/c16-g23-4c-final-integrity-winsta-audit`
Status: **implemented and committed, owner Windows tests/physical acceptance PENDING**.
No production browser/Discord/Steam mouse workaround. No merge to main.

## Why G24, not another G23 mouse patch?

Owner G23.4c native tests passed 27/27, G9 1286/1286,
desktop .NET built with pre-existing CS0649, avatar smoke 908/908.
Three owner access-audit readings were `self_il=medium`,
`target_il=unknown`, `station_write=available`,
`desktop=same focus=stable verdict=inconclusive`.
The owner explicitly closed generic cross-app pointer exploration without
new verified evidence. Gesture mouse continues as opt-in in working
applications, but remains unverified/nonfunctional in Discord/Steam/Ollama
on the tested configuration.

G24 builds a local application-action lane that does not have to
inject OS pointer events when a non-mouse pose is already recognized.
We deliberately start with an **inert, observable local acknowledgement**
before granting chat, mic, window or app command side effects.

## What G24.1 actually delivers

One newly selectable action ID: `capri_status_ping` ("Ping Capri · aksi
lokal, tanpa mouse") in Capri Settings > Gesture Mapping.

- It starts OFF by default. Operator explicitly selects a non-protected
  pose, ticks Enabled, saves the mapping, then approves a NEW G20.2
  gesture session. Profile is frozen for the session.
- C# GUI and Python mapping snapshot both require **Trigger-only,
  Hold=OFF, Move cursor=OFF**. Neutral, Open Palm and cursor-only are
  protected; the separately consented Mic pose is reserved by G23.3m.
- On an approved native Capri session, the local `CapriLocalActionEdge`
  observes exact classified poses *independently* of the mouse gate.
  It requires Open Palm >=150ms, then a continuously held enabled
  action pose for at least max(300ms, configured TriggerMs).
- On the one authorized edge it emits exactly:
  `[C16-G24] action=capri_status_ping`.
  It disarms immediately, never repeats while held, needs a new Open
  Palm for another ping, enforces >=1200ms between accepted emissions,
  stops at **12 local events per session**, and invalidates authorization
  after any no-hand/F12/physical button/stale frame (>700ms)/bad timestamp/
  consent loss.
- The gesture Python owner always calls the OS mouse mapping gate with
  a SAFE no-hand frame on the local action pose. Direct callers of the
  G19 mapping gate also release/freeze a `capri_status_ping` pose;
  there is no mouse/scroll/keyboard dispatch.
- The parent CapriGestureProcess accepts ONLY the fixed token, ONLY
  from the matching current managed child after mapped session start
  and before Stop; independently caps status acknowledgements at 12.
  InputDiagnostic shows:
  `CAPRI | Ping gesture diterima (1/12)`.
  It never executes arbitrary stdout, opens chats, windows or apps,
  turns on mic or calls AI/tools/cloud from this token.
- G23W read-only local pose status can say
  `Pose=shaka Map=local Gate=local`, instead of falsely reporting
  no hand for the mouse gate's deliberate safe pause.
- The selected Mic pose is not borrowed by the local-action lane.
  F12/Stop and all existing G20 owner consent, exclusive lease and
  synthetic mouse release checks remain authoritative.
- This first milestone is an **end-to-end status ping**, not a genuine
  chat/app command or a fix for Discord pointer movement. The next
  G24.x milestone may attach a trusted, separately authorized Capri UI
  command only after validating this fixed event pipeline.

## Limitations / important safety caveat

G24.1 reuses the existing G14 camera and cursor prearm sequence,
including one initial SetCursorPos-to-screen-center operation before
the gate starts. **If Windows refuses the startup pointer move** in
the active target window, the session can still stop before local
actions become available. To test, START the gesture in an application
already verified to work and then move to your target. This increment
does not create a fully camera-only startup mode or claim Discord
compatibility. That would be a separately scoped G24.x change.

A local status acknowledgement means the Capri UI received the action
token. It does **not** mean a target app accepted input or the system
executed a Chat/Shortcut command.

## Offline Windows acceptance

From the repo root:

```powershell
git fetch origin
git switch --track origin/feature/c16-g24-1-safe-capri-local-action-bridge
powershell -ExecutionPolicy Bypass -File .\scripts\g24_1_windows_acceptance.ps1
```

Targets, NOT yet owner-confirmed:
- New `test_c16_g241_capri_local_action.py`: **26/26**
- G9 allowlisted offline gesture: **1312/1312** (+26 from 1286)
- Voice bridge: **9/9**
- .NET `Satou.Desktop` build: PASS (pre-existing CS0649 allowed)
- Avatar smoke: **914/914** (+6 native parser/mapping checks from 908)
- Offline QA never launches camera/mouse/mic or cloud.

## Physical one-session operator checklist

1. Stop any running Capri Gesture (F12/Stop), ensure the desktop is
   in a *known-working*, non-elevated application such as Notepad or
   Firefox. Start Capri normally, not as Administrator.
2. In **Capri Settings > Gesture Mapping**, choose a non-protected
   pose, e.g. `Shaka`. Set action to **Ping Capri · aksi lokal, tanpa
   mouse**, Enabled ON, Trigger ON, Hold OFF, Move cursor OFF, Trigger
   dwell default 300ms. Save the mapping. Do NOT use the reserved
   Hold-to-Talk pose when mic consent is enabled.
3. Return to **Gesture Control**, explicitly click Start and approve
   the local consent popup for the NEW session. No startup auto-camera.
4. Hold **Open Palm** for ~0.2–0.4s, then Shaka for ~0.4–0.7s.
   InputDiagnostic should show `Map=local Gate=local` while posing,
   then `CAPRI | Ping gesture diterima (1/12)`.
5. Keep holding Shaka for >=2 seconds; count must remain 1/12.
   Hold Open Palm again, then Shaka; count should become 2/12 after
   >=1200ms from the previous accepted ping. Do not trigger click,
   scroll, OS keyboard or mic while using this mapped local pose.
6. Press **F12** and confirm no camera or gesture remains active;
   status returns OFF and the local action count resets next session.
7. Repeat with Discord foreground **only after** a working app
   accepted startup. Do NOT treat failure to start the OS cursor as
   failure of the separate status-only policy; record stage/reason.
8. If you do not see the token/status, report the OFF/INPUT status
   and offline test result. No need to share private camera frames
   or applications' window titles.

## Next roadmap after G24.1 physical acceptance

- **G24.2**: per-session allowlisted local Capri UI commands, starting
  with opening the existing chat panel (no keyboard injection), with
  trusted parent session identity, bounded rate and main UI thread
  dispatch; do not auto-open chat without explicit mapping + consent.
- **G24.3**: local avatar menu/emote controls with a dedicated UI owner
  and safe failure behavior (no OS pointer injection).
- **G24.4**: consented app commands through supported APIs/UI
  Automation when suitable. No general synthetic mouse/keyboard
  bypass, no raw app titles from camera/AI, no privilege escalation.
- Preserve all G23.4c unresolved audit evidence as a separate closed
  investigation; no false claims about UIPI or universal pointer.

## Owner acceptance: CS1026 build fix (2026-11-28)

Owner first acceptance log: `Pasted text(20261128-040052).txt`.
Observed, not inferred:
- New G24.1 Python synthetic suite **26/26 PASS**.
- Offline G9 gesture QA **1312/1312 PASS**.
- Voice bridge **9/9 PASS**.
- Native C# build **FAILED** with `CS1026: ) expected` at
  `apps/satou-desktop/CapriGestureMappingPreferences.cs:99:76`.
- `Start-Capri-Full.cmd` could not launch after the same failed build.
- User also briefly ran `.\\Start-Capri-Full.cmd,` with an accidental
  trailing comma; the comma is a PowerShell syntax typo and unrelated
  to the C# build error. Re-running without the comma reached the same
  C# CS1026 problem.

Fix commit `8e0fa5f30c856071da684373d345adcb28ab5d8f` adds the single
missing closing parenthesis at the end of the `Poses.All(...)`
runtime-supported predicate. It does NOT loosen mapping validation or
modify input permissions.

The following are **not yet rerun/verified** after this fix:
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`
- Native smoke expected **914/914**
- Startup and physical Capri ping acceptance.

For an owner already on the branch:

```powershell
git pull --ff-only
dotnet build .\\apps\\satou-desktop\\Satou.Desktop.csproj
powershell -ExecutionPolicy Bypass -File .\\scripts\\g24_1_windows_acceptance.ps1
.\\Start-Capri-Full.cmd
```

If another compile failure appears, stop at that exact reported line
and patch the code, not the security policy. The full offline G9,
desktop build, native smoke and manual physical gesture sequence
remain separate acceptance gates.

