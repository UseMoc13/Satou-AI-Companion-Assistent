# Satou/Capri C16 G24.2 — Five configurable Keyboard Slots

Date: 2026-11-28
Branch: `feature/c16-g24-2-configurable-keyboard-slots`
Base: `feature/c16-g23-4c-final-integrity-winsta-audit`
Status: **implemented and committed; native Windows QA and owner physical acceptance pending**.

## Goal and rollback

Owner requested canceling the G24.1 Ping Capri experiment and completing
the *existing* five "Keyboard slot 1–5" entries in Gesture Mapping.

G24.2 branches DIRECTLY from the previously accepted G23.4c checkpoint,
not G24.1. Therefore it does not inherit any Ping Capri runtime, gesture
lane, parent parser, test or GUI option. The archived G24.1 branch remains
available for historical reference but is NOT this implementation.

Because the owner's local `workspace/avatar/capri-gesture-mapping-v1.json`
may contain a previously saved `capri_status_ping` row, the C# loader
migrates **only that row** to `ActionId=none, Enabled=false` *in memory*,
without deleting or rewriting the owner's JSON. Other poses, timings
and mouse/scroll mappings are preserved. Explicit Save Mapping persists
the migration. If the user leaves the saved file alone, the old row is
still safely migrated on every Load.

## Functional scope

Each of Keyboard Slot 1–5 is a configurable shortcut **preset**:
- In **Settings > Gesture Mapping**, five dropdowns select one preset
  each. Slot defaults are `none` (OFF).
- Choose a separate gesture pose (e.g., Shaka or OK), select
  `Keyboard slot N` as that pose's action, check Enabled, and use
  Trigger-only (Hold=OFF, Move cursor=OFF). One pose maps to one slot,
  but slots can be assigned to any available nonprotected poses.
- The same atomic saved mapping v1 JSON stores an optional array
  `KeyboardSlots` of exactly five fixed IDs. Legacy profiles without
  the array implicitly get five `none` values.
- At **next manually approved G20.2 gesture start**, Capri validates
  and freezes the complete mapping snapshot including all five slot
  values. Neither a Settings edit nor chat/tool request can modify a
  running gesture session. Disabled draft rows remain editable; an
  ENABLED slot with a `none` or invalid preset blocks START before
  camera/input.
- Open Palm must rearm. A stable configured pose triggers a keyboard
  shortcut ONCE after max(300ms, pose TriggerMs). Holding the pose does
  NOT repeat it. Minimum cooldown is 1,200ms; existing G22.2 per-session
  click/navigation rate quota is also shared for keyboard slots.
- Keyboard slots are Windows SendInput `KEYBDINPUT` **chords** (press in
  order, release in reverse). A maximum three keys per chord, six events
  in one call. Partial/failed sends invoke UP-only recovery for the
  allowlisted keys; no DOWN retry or privilege escalation.
- F12, STOP, owner lease, session timer, camera tracking gaps, physical
  mouse takeover and explicit per-session consent remain enforced.
  The native backend rechecks held Ctrl/Shift/Alt/Windows/F12 and target
  keys, physical mouse buttons, the foreground window, and F12 before
  the packet. Do not inject when a physical modifier is already held.
- After a reported successful SendInput submission, the owned child
  prints only `[C16-G24K] slot=N result=submitted` with N in 1..5.
  Capri displays `KEYBOARD | Slot N submitted (respons aplikasi tidak dijamin)`.
  Nothing on the parent side executes arbitrary child stdout or chat
  commands. **Submitted does not prove the application acted.**
- The cursor is NOT moved to send these shortcuts. Raw keyboard text,
  arbitrary VK sequences, shell, app launch, URL, microphone and system
  key combinations are out of scope.

## Preset catalogue

| ID | Display | Typical use |
| --- | --- | --- |
| none | Off | Slot not armed |
| ctrl_c | Ctrl+C | Copy |
| ctrl_v | Ctrl+V | Paste (clipboard may contain private data) |
| ctrl_x | Ctrl+X | Cut |
| ctrl_z | Ctrl+Z | Undo |
| ctrl_y | Ctrl+Y | Redo |
| ctrl_a | Ctrl+A | Select all |
| ctrl_s | Ctrl+S | Save |
| ctrl_f | Ctrl+F | Find |
| ctrl_t | Ctrl+T | New tab in supporting app |
| ctrl_shift_t | Ctrl+Shift+T | Reopen tab in supporting app |
| tab | Tab | Next focus |
| enter | Enter | Activate focused control |
| space | Space | Space/activate focused control |
| escape | Escape | Dismiss a dialog |
| up | Up | Arrow up |
| down | Down | Arrow down |
| left | Left | Arrow left |
| right | Right | Arrow right |

No direct F9, F12, Windows key, Alt+Tab, Alt+F4, Ctrl+Alt+Del or
arbitrary chords. Users can choose among the fixed presets rather than
typing raw shortcuts. Actions are addressed to the **currently focused
application**, not a named/bypassed target process.

## Windows acceptance — run before physical camera test

From the user's repo root:

```powershell
git fetch origin
git switch --track origin/feature/c16-g24-2-configurable-keyboard-slots
powershell -ExecutionPolicy Bypass -File .\scripts\g24_2_windows_acceptance.ps1
```

Expected targets (**not yet run on owner's Windows**):
- New `test_c16_g242_keyboard_slots.py`: **36/36**
- Offline G9: **1322/1322** (previous 1286 + 36)
- Existing VoiceBridge: **9/9**
- .NET desktop `dotnet build`: successful (old CS0649 warning accepted)
- Avatar .NET smoke: **920/920** (previous 908 + 12)
- Python syntax `compileall`: success
- No real camera or OS input during scripted QA.

If the checkout is already on the new branch, use
`git pull --ff-only` instead of `git switch --track`.

## Manual physical verification

1. STOP any active Gesture Control (F12 or Stop).
2. Start `.\Start-Capri-Full.cmd` from a normal (non-elevated) terminal.
3. Settings > Gesture Mapping: set **Keyboard Slot 1** to `Ctrl+F`,
   **Keyboard Slot 2** to `Ctrl+S`, then choose **Shaka** and set
   action to **Keyboard slot 1**, Enabled ON, Trigger ON, Hold OFF,
   Move cursor OFF. Leave the other slots OFF at first.
4. Click **Simpan Mapping**. In Gesture Control choose **Preview OFF**
   for this first test (so OpenCV's preview cannot take keyboard focus),
   then click Start and approve the new session in the local popup.
5. Focus **Notepad or Firefox** after Start, not a sensitive form. Hold Open Palm
   ~200–400ms, then Shaka for ~400–700ms.
6. Check for a Find box in the target application (Ctrl+F) and
   `KEYBOARD | Slot 1 submitted` in Capri Input Live. On Windows
   SendInput success the status means only submission, not app receipt.
7. Keep holding Shaka for >2s. There must not be repeated Ctrl+F.
   Re-arm using Open Palm before another trigger and respect cooldown.
8. Stop with F12 and confirm the camera and input session end. Test
   separate slots and other presets only after the simple case works.
9. You may later test an unsupported pointer app such as Discord,
   but this keyboard work is **NOT** a verified workaround for the
   Windows G23 generic mouse issue. Respect UIPI, target focus, app
   security and operating system boundaries.

## No-go / stop conditions

- C# build or smoke fails: fix exact compile/source issue before camera.
- `KeyboardSlots` wrong length, unknown IDs, missing configured preset
  for ENABLED slot, or mode Hold/Cursor: block start and preserve data.
- No foreground window, held physical keyboard modifiers/buttons, F12,
  unapproved/stale session, invalid motion tracking: never inject.
- SendInput partial/denied: UP-only cleanup, stop the keyboard action;
  no unbounded retries, no automatic admin, hooks or drivers.
- If tests pass and physical key input reaches Notepad, mark G24.2 as
  successfully integrated. If only some apps accept it, limit support
  accordingly; do not infer universal OS compatibility from an API return.

## Code and regression surfaces

- `apps/satou-desktop/CapriGestureMappingPreferences.cs`
  (saved profile, allowlist, Ping migration)
- `apps/satou-desktop/SettingsForm.cs` (five dropdowns, single Save)
- `apps/satou-desktop/CapriGestureProcess.cs` (frozen snapshot and
  fixed status-only child parser)
- `satou/control/gesture_keyboard_slots_g242.py` (immutable IDs/chords)
- `satou/control/gesture_keyboard_sendinput_g242.py` (KEYBDINPUT output)
- `satou/control/gesture_mapping_profile_g193.py` (strict parse)
- `satou/control/gesture_mapping_gate_g193.py` (consent/gate/quotas)
- `satou/control/gesture_windows_input_g14.py` (narrow native method)
- `satou/control/gesture_runtime_g14.py` (status-only event)
- `tests/test_c16_g242_keyboard_slots.py` (36 offline cases)
- `apps/satou-desktop-smoke/Program.cs` (+12 smoke checks)
- `scripts/g24_2_windows_acceptance.ps1` (offline automated QA)

Windows API references:
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-input
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-keybdinput
