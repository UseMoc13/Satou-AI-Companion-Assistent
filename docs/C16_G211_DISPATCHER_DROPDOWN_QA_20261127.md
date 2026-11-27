# C16-G21.1 — Mouse/Scroll Dispatcher Audit + Settings Dropdown Focus Stability

**Date:** 2026-11-27 WIB  
**Branch:** `feature/c16-g21-1-mouse-dispatch-dropdown-focus-stability`  
**Parent:** `feature/c16-g20-2-minimal-button-confirmation`  
**Windows build/offline/native acceptance G21.1:** **PENDING** (source changes committed to GitHub; no local Windows or real camera execution by assistant).

## Owner's actual G20.2 evidence (log 20261127-092819)

- `py_compile gesture_runtime_g14.py gesture_tuning_g15.py`: PASS.
- G20 focused versioned Python protocol: **10/10 PASS**.
- G9 curated Python offline: **824/824 PASS**, camera OFF, cursor moves 0, cloud OFF.
- .NET desktop build: **SUCCESS** with only historical `CS0649 SettingsForm.receiveFacts` warning.
- C# desktop smoke: **786 checks / 0 failures PASS**.
- `.\Start-Capri-Full.cmd` reached Capri Voice F9-ready.
- Owner explicitly says G20.2 simplified confirmation popup succeeds. Do **not** infer successful native hold/F12/Stop/release or sustained gesture FPS from this console log alone.
- Owner now reports another Settings dropdown closes/disappears immediately when clicked. **Exact selector not identified**. Earlier issue was specifically custom Gesture Mapping pose/action popovers, but default `MakeChoice` WinForms ComboBoxes also exist throughout Settings. Avoid claiming exact native root cause without a UI reproduction.

## G21.1 scope — preserve already-supported actions, no new capability

The existing `MappedGestureGate` (G19.3/G19.5) already implements click/hold/scroll, safety prearm/re-arm, F12, physical mouse takeover, neutral/open-palm release and rate budgets. G21.1 must NOT duplicate the existing Win32 driver, bypass G20.2 button confirmation, activate a camera on import, authorize keyboard/mic, or enable the still-blocked Drag/Forward/Backward actions.

- New pure local `satou/control/gesture_mouse_dispatch_g211.py` exports a **fixed route table** for `left_click`, `right_click`, `middle_click`, `left_hold`, `right_hold` and a fixed scroll whitelist. It never dynamically constructs a cursor method from mapping text. Invalid actions/modes fail closed; middle wheel-click remains Trigger-only; left/right Trigger+Hold combinations from G19.2.5 remain valid.
- `guarded_dispatch` calls exactly one allowlisted cursor method after the existing gate's `_input_safe` guard; no retries of DOWN/click on failed API return/exception. Existing G14 guard owns F12 and pointer readback, G19.3 rolling budgets, dwell/cooldown, pose transitions and UP-only retry on STOP. Directional/universal scroll routes are validated with `move_cursor=False`, preserving a stationary pointer. The same immutable per-session G19 profile and native backend are reused.
- `satou/control/gesture_mapping_gate_g193.py` now resolves the button/scroll route using the safe resolver. No changes to raw Win32 SendInput, backend allowed methods, gesture identity, mapping JSON schema, rate caps, 10/Manual session timer, camera, Chat or voice.
- New `tests/test_c16_g211_mouse_dispatcher.py` with **13 fake-only** contracts: fixed button/scroll catalogue, middle trigger-only, reject arbitrary/dynamic input, deny when F12/takeover, single call, backend failures, G19 fake runtime click once-per-rearm, right-hold release on lost hand, stationary scroll. Curated G9 target **837/837** (824 parent owner PASS + 13 new), still pending on G21.1 Windows.

## Settings dropdown fix (two layers)

**Reasoned source hypothesis, NOT native-proven root cause:** Capri avatar's `EnsureTopmost(force: true)` can reassert its HWND while Settings' standard WinForms ComboBox list or custom ToolStripDropDown is opening; the custom mapping list also had native `AutoClose=true`, which can interpret focus/z-order change as an outside click and immediately dismiss. Past G19.2.4 confirmed a *separate* `ObjectDisposedException` on synchronous popup disposal; do not reintroduce that.

- `SettingsForm.cs`: recursively attach dropdown open/close tracking to all current native ComboBoxes (including choices not created by `MakeChoice`) and expose `HasOpenDropdown`. Custom Gesture Mapping pose/action picker reports visibility too. When one of these dropdowns is active, `AvatarForm.EnsureTopmost` temporarily skips only its **z-order reassert**; Capri remains topmost, existing dock, voice, cursor, F12 and settings focus behavior are untouched.
- Custom `CapriMappingPopupChoice` now has `ToolStripDropDown.AutoClose=false` to prevent eager native menu-filter auto-dismiss. Add an explicit UI-local `IMessageFilter` for outside button-down, using screen-coordinate `CapriMappingPopupDismissPolicy.ShouldDismiss`; clicks inside picker or list do NOT close it. Filters do not consume pointer messages. ESC, Enter, selection, click outside, Settings owner hide/deactivation, page switch and owner disposal all request bounded deferred close/dispose; remove the filter on actual `Closed`. No global message hooks, camera access or other processes are accessed.
- `SettingsVisualTheme.cs` adds the pure `CapriMappingPopupDismissPolicy` helper for unit-smoke geometry. Three new headless C# smoke checks cover inside/outside click and owner focus guard; **desktop smoke target 789 checks / 0 failures** (786 G20.2 parent PASS +3), not yet owner-tested.
- User's saved Gesture Mapping choices/selection event handlers and non-Gesture Settings content remain unchanged. Native QA should check BOTH custom pose/action selectors and ordinary ComboBoxes (speed, duration, themes, etc.), since owner did not name which dropdown disappeared.

## Commands — Windows fake-only tests FIRST, camera OFF

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-1-mouse-dispatch-dropdown-focus-stability

python -m py_compile satou/control/gesture_mouse_dispatch_g211.py satou/control/gesture_mapping_gate_g193.py satou/control/gesture_runtime_g14.py
python -m unittest discover -s tests -p "test_c16_g211_mouse_dispatcher.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Expected ONLY; Windows G21.1 results unknown:** focused new 13/13; existing G19.3 27/27; curated 837/837; .NET build SUCCESS (historical warning possible), smoke 789/0. Do not run camera/input if offline C# or Python fails. Repair on a small forward branch; never reset or delete user backups.

## Native acceptance once offline green

1. Run `.\Start-Capri-Full.cmd`, leave gesture camera OFF. On Capri Settings, test `Gesture Mapping → Pilih pose`, `Aksi untuk pose`; repeat 20 clicks, selection, ESC, click outside, page switch and reopening. The menu must not disappear immediately without selection or outside click; selection must persist when Save is pressed. Test generic `Kecepatan cursor`, `Durasi sesi`, dock/theme selectors as well. Verify no `ObjectDisposedException` or desktop-process exit. Native screenshot and *redacted* `desktop-errors.log` are useful if issue persists.
2. Start Gesture through G20.2 compact popup from Settings and Chat `/` on a disposable empty desktop. Cancel leaves camera OFF, actual Mulai starts only one process. With an authorized safe mapping test once-only left/right/middle click, left/right hold/release, scroll pointer stationary, real F12 and Capri STOP, manual pointer takeover and camera-stop/release. Do not use actual file delete, destructive UI, password fields or production apps.
3. Read existing numeric FPS / Infer / Kamera read / Frame drop if native movement still stutters, as G19.6 live performance was not measured in the supplied log.
4. If G21.1 native safety passes, next milestone **G21.2: Drag & UP-only release hardening**; forward/backward G22, Mic Hold G23, 5 allowlisted keyboard slots G24 and full QA G25 remain separately gated and are NOT implemented by G21.1.

**Preserve** Capri Night City Chat/All Chat, Supertonic/F9 mic, avatar poses, G20.2 centered two-button approval, G19.6 one-slot camera, G19.5 click wheel, G19.5.1 micro-jitter smoothing, F12/STOP, all untracked owner files: `.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, miscellaneous scratch files and local audio manifests. Never use `git clean`, `git reset --hard`, blanket stage, force push, or auto-permission of desktop actions.
