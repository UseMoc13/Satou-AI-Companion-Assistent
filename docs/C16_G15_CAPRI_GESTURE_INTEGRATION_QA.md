# C16-G15 — Capri Gesture Control Settings + Explicit Local Process Owner

**Date:** 2026-11-27  
**Branch:** `feature/c16-g15-capri-gesture-settings-controller`  
**Parent:** `feature/c16-g14-4-subpixel-pointer-easy-scroll`  
**State:** code and tests committed; **Python 617/617 and desktop smoke/build on Windows NOT VERIFIED YET**. This is a UI/bridge integration milestone, not a completed native hardware acceptance.

## Owner evidence and scope

Owner decided to integrate the gesture system into Capri before further tuning. Provided G14.4 log:
- `test_c16_g144_slow_cursor_easy_scroll.py`: **13/13 PASS**.
- `test_c16_g144_startup_center_scroll_stationary.py`: **4/5 PASS**, one failure: `test_center_is_applied_exactly_once_before_gesture_control` expected final cursor location `(960,540)` but found `(1084,540)`. This was a **test expectation error** because a gesture may move the pointer after it has been centered once; test now checks first center movement and single invocation, not fixed final position.
- G9 aggregate failed at the same startup-center test; **NO overall 593/593 PASS** claim is permitted for that owner log.
- Two real G14.4 sessions: `cursor_move_failed; frames=1747; moves=965; left=7; right=0; scrolls=0`, then `manual_pointer_takeover; frames=1321; moves=474; left=1; right=1; scrolls=2`. Those remain **open physical reliability issues**; G15 does not disguise, auto-retry, or disable the safety checks.

## What is now integrated

The WinForms Capri desktop Settings exposes **Capri Gesture / Gesture Control**, with the same Night City theme and scrollable layout. Other character profiles (Satou, etc.) do NOT expose this Capri-specific page. New sources:

- `apps/satou-desktop/CapriGesturePreferences.cs`: local bounded preferences at `workspace/avatar/capri-gesture-preferences.json`. Validates fields and rejects duplicate JSON keys/oversized or symlinked settings; saves atomically. **No permission or consent is stored**.
- `apps/satou-desktop/CapriGestureProcess.cs`: one owned local Python child process using the known `workspace/.venv-gesture/Scripts/python.exe`. No PATH-based fallback, shell evaluation, arbitrary command/file dispatch, voice/LLM/Groq routes, or auto-launch at app startup. Relays the user's **manually typed** exact consent to the Python CLI via redirected stdin. Reads only whitelisted constant `camera_active` and `input_armed` markers plus sanitized final stopped reason to display status. A second Start is refused while the first process exists.
- `apps/satou-desktop/SettingsForm.cs`, `SettingsVisualTheme.cs`, `AvatarForm.cs`: Capri-only page with Start, Stop, status, preset fields and independent toggles. AvatarForm owns the session so hiding Settings does not orphan it. Leaving Capri or closing the avatar requests graceful termination.
- `satou/control/gesture_tuning_g15.py`: strict pure validated `GestureTuning`; Python CLI accepts one exact positional `--capri-gesture-g15` argument grammar, rejects invalid values **before camera access**.
- `satou/control/gesture_runtime_g14.py`: G15-configured G14.4 physical gesture run with per-session typed consent, optional bounded profile, cooperative `STOP GESTURE G15` stdin watcher. EOF of Capri's private stdin also requests cleanup. F12/ESC/Q/window close/takeover/lease lock and existing `finally` UP-only release still work. Existing G14.4 `--three-gesture-balanced/fast` CLI is retained unchanged.
- `gesture_three_modes_g14.py`, `gesture_palm_deadzone_g141.py`, `gesture_windows_input_g14.py`: settings affect gesture gain, smoothness, scroll trigger/amount and thumb palm-zone overlay/classification. Disabled left/right gestures become **cursor-only**; disabled fist scroll freezes cursor and emits no wheel.

## User-facing settings

| Capri UI | Valid values | Default | Actual effect |
| --- | --- | --- | --- |
| Cursor speed | Balanced / Fast | Balanced | Existing screen movement profile and per-frame cap |
| Cursor sensitivity | 70–150% | 100% | Multiplier for bounded cursor mapping |
| Smoothing | Smooth / Balanced / Responsive | Balanced | Validated adaptive EMA alpha preset |
| Scroll sensitivity | 70–150% | 100% | Relative fist displacement threshold |
| Scroll amount | 120 / 240 / 360 units | 240 | One WHEEL/HWHEEL event magnitude |
| Thumb palm deadzone | 80–120% | 100% | Thumb folded zone width and matching camera overlay |
| Left hold | OFF/ON | **OFF** | Explicit thumb+index button hold |
| Right hold | OFF/ON | **OFF** | Explicit ✌️ button hold |
| Four-way scroll | OFF/ON | ON | Bounded fist wheel; pointer never moves while scrolling |

Settings apply to the **next** manually started session; Save alone does NOT open a camera or edit a live control loop. Gesture meaning is not remappable in this milestone. Existing F12 and local GESTURE lock are NOT configurable off. For destructive actions enable left/right toggles manually.

### Manual session lifecycle

1. Start the desktop app; choose Capri Desktop (or managed Capri) and open **Capri Settings → Gesture Control**. **No camera auto-start**.
2. Set speed, smoothing, sensitivities, thumb deadzone, scroll amount, and optional click/hold enables; click **Simpan preferensi**.
3. In the permission text field, type exactly **`IZINKAN KONTROL GESTUR DESKTOP G15`** and click **START GESTURE**. The typed phrase is not persisted. A new explicit consent is mandatory for each subsequent Start.
4. The controller starts only `workspace/.venv-gesture/Scripts/python.exe -u -m satou.control.gesture_runtime_g14 --capri-gesture-g15 ...` with validated fixed positional values and private redirected stdin. Python checks the typed consent AGAIN. Camera setup and a stable F12/mouse prearm occur before the pointer is centered once on primary display; no uncontrolled snap-back during scroll.
5. Status progresses `STARTING` → `CAMERA ON` → `ACTIVE` → `OFF · reason`. There are no image, coordinate, memory or cloud payloads; stdout is not shown verbatim.
6. **STOP / RELEASE** writes `STOP GESTURE G15`, requests stdin EOF and allows Python `finally` to release buttons and close camera. **F12** and ESC/Q/close camera window remain fallback stops. The Capri process does not forcibly `Kill` the child, because a forced kill could leave synthetic mouse buttons held; if STOP cannot be delivered, UI reports that F12 must be used.
7. Closing Capri or switching away from Capri requests the same graceful shutdown. If a child process is unresponsive (e.g. hung camera driver), Stop can be delayed and must not be reported as closed before the child exits.

### Existing gesture map remains

✊ = 4-way vertical/horizontal scroll, cursor fixed; 👍+👆 = hold left (when enabled); ✌️ = hold right (when enabled); 🖐️ = cursor frozen + release holds; other visible poses = cursor movement only; no/ambiguous hand = freeze or safe move-only as previously, without destructive arming.

## Native QA commands on Windows

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g15-capri-gesture-settings-controller

# All offline / mock only; no native camera or cursor activity
python -m unittest discover -s tests -p "test_c16_g15_capri_gesture_settings.py" -v
python -m unittest discover -s tests -p "test_c16_g144_startup_center_scroll_stationary.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline

# WinForms settings/gesture process owner smoke (no camera activation)
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# Desktop build
dotnet build apps/satou-desktop/Satou.Desktop.csproj
```

**Targets only:** G15 targeted **24/24**, corrected G14.4 startup center **5/5**, aggregate **617/617 curated offline tests** across 34 suites, desktop smoke and build PASS. These results have **NOT** been executed on the owner's Windows. If any fail, do not proceed to physical gesture testing.

Then run the desktop in the user's normal Capri mode, or standalone preview for UI verification:

```powershell
dotnet run --project apps/satou-desktop/Satou.Desktop.csproj
```

Select Capri Desktop in Appearance if the standalone preview does not start in Capri mode. Open Gesture Control. Test saving/restoring a profile and that no camera is opened by loading settings. Try wrong consent (must remain OFF), then type G15 exact consent with left/right holds OFF for initial pointer+scroll testing over an innocuous scrollable window. Watch CAMERA ON/ACTIVE/OFF states. Stop from Settings during fist scroll, and verify no cursor movement and camera closure; separately use F12. Only later turn on hold toggles and test in disposable Notepad. F12 and the mouse should remain accessible.

## Known follow-ups / limitations

- **G14.4 real `cursor_move_failed` and `manual_pointer_takeover` still occur.** G15 does not resolve these and should not weaken the 6px physical-pointer-takeover check, click-release failsafe or desktop lock.
- Camera FPS and Windows driver interactions can still make slow motion look stepped. G15 now allows tuning from UI instead of hard-coding every tweak. User should first choose Balanced cursor speed, Smooth/Responsive and appropriate sensitivity to compare.
- Capri UI Start/Stop and pipe-based cooperation require real Windows verification; no claim that the child gracefully released on real stop has been proven yet.
- Independent external PC Control applications still require owner coordination: the G7 lock is cooperative only, not a system-global arbiter. Do not run two physical input controllers.
- No runtime gesture model, cloud provider, local Qwen routing, STT/TTS, memory, screenshot, file or app-control permissions have been changed.

Never run `git clean`, `git reset --hard`, `git add -A`, remove virtualenv/model files or force push. The parent remains an independent rollback branch.
