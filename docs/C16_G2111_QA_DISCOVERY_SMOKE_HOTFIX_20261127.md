# C16-G21.1.1 — Focused Test Discovery & Desktop Smoke Build Hotfix

**Date:** 2026-11-27 (Asia/Jakarta)
**Branch:** `feature/c16-g21-1-1-qa-discovery-smoke-contract-fix`
**Parent:** `feature/c16-g21-1-mouse-dispatch-dropdown-focus-stability`
**Status:** source hotfix committed; owner Windows rerun PENDING. Do not claim all QA green yet.

## Observed owner Windows log (Pasted text 20261127-093911)

| Check | Actual observation |
|---|---|
| `git switch --track` G21.1 | Success |
| `py_compile` G211/ G193 gate/ G14 runtime | Success, no error output |
| Focused `test_c16_g211_mouse_dispatcher.py` | **26/26 PASS**, not the expected 13; 13 imported G193 TestCase methods also auto-discovered |
| Focused `test_c16_g193_mapping_runtime_optin.py` | **27/27 PASS** |
| G9 curated offline | **BLOCKED** at G211: observed **26**, expected **13**, `failures=0, errors=0`, reason `count_mismatch`; **837/837 NOT established** |
| `.NET main desktop build` | **SUCCESS**, historical `CS0649 SettingsForm.receiveFacts` only |
| `dotnet run ... Desktop.Smoke.csproj` | **COMPILE FAIL** `Program.cs(4830,39): CS0246 SettingsForm not found`; **789/0 NOT established** |

No actual camera/gesture F12/Stop/pointer takeover or dropdown click interaction was reported in this log. These failures are **test ownership/dependency defects**, not proven native gesture input failure. Preserve the user's known Settings dropdown issue as native QA PENDING.

## Precise root causes and hotfix

**Python:** In `tests/test_c16_g211_mouse_dispatcher.py`, the top-level `from test_c16_g193_mapping_runtime_optin import G193FakeInputGateTests` binds a `unittest.TestCase` subclass in the G211 test module. Standard `unittest discover` finds that imported class in addition to the 13 declared G211 tests, yielding 26. Replace with module alias `import test_c16_g193_mapping_runtime_optin as g193_fixtures` and instantiate `g193_fixtures.G193FakeInputGateTests()` inside 3 integration tests. The imported module is not itself a `TestCase` subclass. Existing G193 dedicated 27-case suite remains independently discoverable. **No G211 behavior, assertion, safety gate or quota was changed.** Expected G211 focused now **13/13**, and G9 837 (824 previously verified G20.2 +13 new) if no further failures.

**C#:** `apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` deliberately compiles a curated set of self-contained source files, including `SettingsVisualTheme.cs`, but not huge `SettingsForm.cs`. G21.1 added `typeof(SettingsForm)` to Program.cs; the smoke build therefore fails at compile time. **Do not link the entire WinForms SettingsForm with its many dependencies just for smoke.** Extract actual dropdown-open state into `CapriSettingsDropdownFocusGate` (a pure `HashSet<object>` and custom mapping visibility flag) inside already-linked `SettingsVisualTheme.cs`. Wire `SettingsForm.TrackSettingsDropdowns` native `DropDown`/`DropDownClosed`/`Disposed` to the same gate, and route mapping popup visibility into it. `SettingsForm.HasOpenDropdown` now delegates to this gate, so Capri's `AvatarForm.EnsureTopmost` uses the same runtime behavior. Replace the failing reflection with **one headless smoke assertion** testing closed → native open (deduplicated) → native closed while mapping is open → fully closed. The total number of smoke assertions stays **789**; the build no longer references unavailable `SettingsForm`.

## Scope and safety invariants

- **DO NOT MODIFY** G21.1 mouse dispatcher and G193 gate runtime or their 13 tests beyond import binding; camera reads, F12, manual STOP, all synthetic mouse UP-only safeguards, physical pointer takeover, timers, action budgets and consent remain unchanged.
- Preserve G21.1 custom dropdown explicit outside-click/ESC/selection and deferred close/dispose design; no new process-wide hooks and no claim native popup is fixed until owner checks it on Windows.
- Keep G20.2 minimal center-screen Batal/Mulai consent, Capri Chat `/` Start, Voice F9, Chat/All Chat, avatar and all local settings.
- Preserve all user untracked backups, scratch JSONs and audio manifests; do NOT run `git clean`, `git reset --hard`, mass stage or force-push.

## Windows QA commands (camera OFF for all automated tests)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-1-1-qa-discovery-smoke-contract-fix

python -m py_compile satou/control/gesture_mouse_dispatch_g211.py satou/control/gesture_mapping_gate_g193.py
python -m unittest discover -s tests -p "test_c16_g211_mouse_dispatcher.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

**Targets, not yet G21.1.1 Windows results:** 13/13 G211 focused; 27/27 G193 focused; 837/837 curated G9; .NET desktop build SUCCESS (historical CS0649 may remain); C# smoke **789 checks / 0 failures**. If any check fails, stop and forward-fix; do not start webcam before automated QA is green.

## Real UI and physical input acceptance AFTER automation

Launch `.\Start-Capri-Full.cmd`, then test both **Gesture Mapping pose/action popups** and ordinary Settings dropdowns (speed/duration/theme): 20+ open/select/ESC/outside/page-switch cycles each, no immediate disappearance, no lost item, no `ObjectDisposedException`. Then on a disposable empty test window with an explicitly approved G20.2 session, verify one click per neutral re-arm, right/left Hold release, scroll while cursor remains stationary, **F12**, STOP and physical mouse takeover. No native acceptance should be claimed from offline counts.

If these gates pass, proceed to **G21.2 Drag & Release reliability** on a separate branch. G22–G25 still require separate permissions/QA.

Previous roadmap: [G21.1 initial QA](C16_G211_DISPATCHER_DROPDOWN_QA_20261127.md), [Tracker](C16_GESTURE_PROGRESS_TRACKER.md), [Project status](PROJECT_STATUS.md).
