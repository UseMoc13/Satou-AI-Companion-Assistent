# C16-G22.1 — Bounded foreground Forward/Backward navigation (2026-11-27 WIB)

**Implementation branch:** `feature/c16-g22-1-bounded-foreground-navigation`  
**Parent:** `feature/c16-g21-5-rate-hint-index-tip-cursor-consistency` (owner automated Windows **18/18 focused**, **915/915 G9 curated**, **824/0 desktop smoke**, .NET build SUCCESS; owner says "sepertinya sudah aman").  
**PRE-CODE BACKUP:** [C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md](C16_G221_PREUPDATE_BASELINE_BACKUP_20261127.md), commit `5463b92e2102c30eb0372a92c107d442ade4a4ea`.

> **G22.1 WINDOWS TEST STATUS: PENDING**. Implementation and synthetic tests are committed to GitHub, but they have NOT been executed by the owner yet. Do not claim G22 is approved or that real XBUTTON navigation works before Windows and native UI tests.

## User-facing functionality

Settings → Capri Avatar → **Gesture Mapping**:
- Choose a specific pose (17-gesture catalog), action **Forward** or **Backward**, tick Enabled and Save.
- UI enforces **Trigger ON, Hold OFF, Move cursor OFF** for enabled navigation. The rule is enforced again in C# `RuntimeSupported` at Start and in Python snapshot parser + runtime. Disabled old nav drafts remain editable and OFF.
- Saving settings does not open camera, navigate a page or mutate the active session.
- Start a **NEW** G20.2 popup `Mulai`–approved session, then make deliberate **Open Palm >=150ms** and hold selected nav gesture >= configured TriggerMs (20–1500ms). A successful pose fires exactly ONE XBUTTON pair. Another Open Palm rearm is required for a second action. Cooldown 20–2000ms and real frame delays still apply.
- **Backward** uses Windows `MOUSEEVENTF_XDOWN/XUP` with `XBUTTON1`. **Forward** uses `XBUTTON2`. These are physical mouse side-button events; behavior depends on whether the target browser/File Explorer supports the event. **No keyboard Alt+Left/Right, no URLs, no Browser API, no cloud, no script.**

### Foreground target safety policy

Navigation requires **all** of the following at action time, otherwise the gesture is safely paused/disarmed with reason `mapped_navigation_target_unavailable` and **no SendInput**:

1. Windows foreground top-level window available; no child/unknown root.
2. Windows mouse position lies over that SAME foreground window (mouse `WindowFromPoint` and `GetAncestor(..., GA_ROOT)` equal foreground). If cursor points at desktop, avatar overlay, background app, taskbar, permission popup or another window, deny.
3. Active window process executable obtained via Win32 `OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION)` and `QueryFullProcessImageNameW`, with exact basename/class pair:
   - `chrome.exe` + `Chrome_WidgetWin_1`
   - `msedge.exe` + `Chrome_WidgetWin_1`
   - `firefox.exe` + `MozillaWindowClass`
   - `explorer.exe` + `CabinetWClass` or `ExploreWClass`
4. Existing Gesture exclusive lease, F12, physical mouse buttons (including XBUTTON1/2), pointer takeover, session consent and rate/cooldown guard pass. Native adapter checks foreground AND emergency inputs again just before XDOWN.
5. Button press pair must deliver both events; partial/failed send attempts **UP ONLY** (no second DOWN), stops the active gesture session fail-closed.

Process basename/class matching is an **accidental-target guard**, not a claim of strong OS executable authenticity or an atomic guarantee against the foreground changing between checks. Unknown browsers/classes are denied rather than using unsafe shortcuts or arbitrary Win32 messages. Real native verification is mandatory.

## Preserved safety

- Existing 17 pose IDs / exact old 13→17 migration, Capri UI single-dropdown lifecycle.
- G21.5 selected cursor anchor 8/6/5/9 and pointer smoothing; navigation NEVER moves cursor and never activates its own cursor anchor.
- Protected no-hand/Open Palm release, 150ms neutral rearm, F12/STOP, physical takeover, tracking gap, pause-release and UP-only hold recovery.
- G21.4 Trigger/Hold/Cooldown 20ms minima still editable; navigation only Trigger (Hold and MoveCursor forbidden).
- **Shared 12 successful button/nav events per rolling 30sec**; 4 drag starts/30sec and 100 scroll events/60sec remain. The quota refills without autotrigger; new neutral rearm is mandatory.
- Mic and keyboard slot actions remain disabled and rejected by both C# and Python.
- Native target validation reads only ephemeral Win32 HWND/class/executable info and pointer *location*; does not write paths, image frames, keys, browser URLs, file names or cloud data into logs.

## Changed source

| File | Scope |
|---|---|
| `satou/control/gesture_navigation_policy_g221.py` | Pure exact XBUTTON enum and exact allowlisted process/class/HWND equality policy |
| `satou/control/gesture_windows_input_g14.py` | Native local HWND/hover/process check; one XBUTTON1/2 DOWN+UP paired event; failed pair UP-only recovery; physical XBUTTON and F12 guards |
| `satou/control/gesture_mouse_dispatch_g211.py` | New `navigation_route` outside original six click/hold routes, guarded fixed navigation method allowlist |
| `satou/control/gesture_mapping_profile_g193.py` | Enabled forward/backward now permitted **only Trigger ON, Hold OFF, MoveCursor OFF**; disabled legacy draft behavior unchanged |
| `satou/control/gesture_mapping_gate_g193.py` | Specific nav branch after stable/rearm/hover checks, before ordinary button route; disarm on unknown target, one success per rearm, shared budget, per-action NAV RATE & safe preview hints |
| `apps/satou-desktop/CapriGestureMappingPreferences.cs` | Same allowlist + runtime mode validation; preserve schema-v1 and old saved mapping |
| `apps/satou-desktop/SettingsForm.cs` | Existing Forward/Backward entries now selectable for enabled action; auto-sanitize Trigger-only without cursor; updated help text |
| `tests/test_c16_g221_bounded_foreground_navigation.py` | **41 fake-only tests**, including strict snapshot parsing, Windows HWND context policy, native fake SendInput pair+UP-only, F12/physical XBUTTON guard, no repeat, pose switch/rearm, quota |
| `satou/control/gesture_qa_bundle_g9.py` and `tests/test_c16_g9_offline_qa_bundle.py` | Curated fixed allowlist total **956** (915+41) |
| `apps/satou-desktop-smoke/Program.cs` | **10 new C# smoke checks** for safe defaults, valid nav mapping, invalid modes, no Mic/keyboard, save/reload and next-session snapshot |

## Windows offline QA — run before camera

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g22-1-bounded-foreground-navigation

python -m py_compile satou/control/gesture_navigation_policy_g221.py satou/control/gesture_windows_input_g14.py satou/control/gesture_mouse_dispatch_g211.py satou/control/gesture_mapping_profile_g193.py satou/control/gesture_mapping_gate_g193.py
python -m unittest discover -s tests -p "test_c16_g221_bounded_foreground_navigation.py" -v
python -m unittest discover -s tests -p "test_c16_g215_cursor_anchor_rate_hints.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
.\Start-Capri-Full.cmd
```

**TARGET ONLY, NOT TESTED:** G22.1 focused **41/41 PASS**, G21.5 **18/18 PASS**, curated G9 **956/956 PASS** (camera OFF, cursor_moves=0, cloud OFF), .NET build SUCCESS (historical CS0649 tolerated), desktop smoke **834 checks, 0 failures**, Capri F9 Voice ready.

## Native acceptance checklist (only after offline and smoke PASS)

1. Open Capri with Gesture OFF. Settings → Gesture Mapping, select a harmless non-default pose (e.g. Shaka) and **Backward**, Enable ON, Trigger ON, Hold OFF, MoveCursor OFF; save. Verify 17 pose labels, dropdown closes on ESC/outside/change page and no camera/input on Save.
2. Open a **non-sensitive, disposable** Chrome/Edge/Firefox tab with a few navigable pages or a safe File Explorer folder; ensure active browser/window *and physical cursor is over it*. Press Start gesture, approve Mulai. Open Palm >=150ms then mapped pose >=TriggerMs. Confirm exactly one **Back**. For **Forward**, change mapping, STOP, SAVE, approve NEW session and confirm exactly one Forward. These tests navigate only the app under cursor.
3. Hold same gesture for several seconds: **no repeated navigation**; moving browser cursor to desktop / taskbar / Capri overlay, changing focus, or unsupported app must give `mapped_navigation_target_unavailable` and never navigate. Move back to supported app, perform fresh Open Palm rearm. Rate count remains bounded.
4. Confirm F12/STOP/physical XBUTTON takeover block navigation, no lingering mouse DOWN; no cursor motion from Forward/Backward; scrolling remains cursor-stationary; user-selected cursor landmark remains unchanged.
5. Regression: Voice F9 / Chat UI / mapping dropdown / 3-finger gestures / Hold/Drag release / preview minimized OFF / long sessions.

**Do not run uncontrolled browser navigation on private tabs, purchases, payment forms, confidential sessions or Explorer unsaved file workflows.** Do not claim this milestone live-accepted until owner reports explicit native results.

## Following milestone
G23 Capri Mic hold-to-talk remains **planned and unavailable** pending this G22.1 Windows/native gate and independent VoiceEngine concurrency/permission audit. G24 five restricted keyboard slots and G25 integration also remain future gated work.

**Owner local files:** never `git reset --hard`, `git clean`, `git add .`, `git stash -u`, force push, or overwrite private local JSON/.env backup.
