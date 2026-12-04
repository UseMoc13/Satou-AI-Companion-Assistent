# C16-G21.1.2 — Single Gesture Mapping Popup Lifecycle + CloseCalled Hotfix

**Date:** 2026-11-27 (Asia/Jakarta)  
**Branch:** `feature/c16-g21-1-2-single-dropdown-lifecycle-hotfix`  
**Parent:** `feature/c16-g21-1-1-qa-discovery-smoke-contract-fix`  
**Windows G21.1.2 acceptance:** **PENDING**. This is a GitHub source change, not a native UI demonstration.

## Owner actual evidence from 20261127-094810 and screenshots 094703 / 094732

- Checked out **G21.1.1** successfully; numerous untracked local backups/scratch files remain present and must not be cleaned.
- New G21.1 Python focused **13/13 PASS**; G19.3 focused **27/27 PASS**; G9 curated offline **837/837 PASS** (`camera=OFF; cursor_moves=0; cloud=OFF`).
- .NET main desktop build **SUCCESS**, only historical `CS0649 SettingsForm.receiveFacts` warning; desktop smoke **789 checks / 0 failures PASS**.
- Capri Full startup reached Voice F9-ready. The log does not verify any native gesture F12/STOP/UP-only cleanup or real camera performance.
- **Native screenshots do show a real UI bug that the tests did not catch:** In Capri Settings → Gesture Mapping, the *Aksi untuk pose* dropdown stayed open; an additional *Pilih pose* popup appeared behind it; after switching Settings navigation to **Teleport FX**, the old Gesture Mapping popup still floated on top of the native Teleport FX ComboBox. User reports it cannot be closed and multiple dropdowns can overlap.

## Precise root cause (WinForms close semantics)

G21.1 changed custom `ToolStripDropDown.AutoClose=false` to prevent instant dismissal caused by WinForms native menu filtering/z-order. However the existing `RequestClose(reason)` still passed `AppClicked`, `ItemClicked`, `Keyboard`, and `AppFocusChange` to `popup.Close(reason)`. .NET WinForms' `ToolStripDropDown` closing logic **pre-cancels non-`CloseCalled` close reasons when `AutoClose=false`**. As a result, popup closing **never completed**, the `Closed` handler never removed the message filter nor cleared popup visibility, and the top-level HWND could linger above other Settings pages. Page/button `VisibleChanged` handlers only queued these ineffective close reasons.

G21.1.2 keeps `AutoClose=false` to avoid the previous instant-dismiss regression, but converts **every explicitly requested close** to `ToolStripDropDownCloseReason.CloseCalled` through pure `CapriMappingPopupClosePolicy.ExplicitReason`. The original reason remains in the request API for intent; the effective WinForms close reason is always `CloseCalled`. This lets `Closed` fire; the existing logic removes the per-popup `IMessageFilter`, detaches owner events, resets dropdown focus state, clears the active picker, and **defers Dispose until after the reentrant WinForms message**. This avoids reinstating G19.2.4 synchronous `ObjectDisposedException`.

## Single-popup ownership, page/navigation safety

- New pure `CapriMappingPopupSessionGate` in `SettingsVisualTheme.cs`, scoped to **one SettingsForm instance**. At most ONE picker may acquire the native popup slot; opening a different picker queues its retry and requests closing the old one. Retry happens **only after** the actual old `Closed` event. Late Closed notifications cannot clear the new owner.
- `SettingsForm.SelectPage` explicitly calls `mappingPopupSession.CloseAll()` **before** changing page visibility. This cancels any pending future popup; navigating to Teleport FX/other pages cannot resurrect a Gesture Mapping list after cleanup. The same cleanup is requested when Settings is hidden/closing or when a standard native ComboBox is opened. The old custom popup also retains ESC, item click, outside-click and picker-toggle closure.
- No change to saved Gesture Mapping selection, serialized profile, G20.2 Night City two-button consent, G21.1 mouse/scroll dispatcher, native mouse backend, camera/F12/STOP/pointer takeover, Chat/All Chat or voice/mic. No new mouse or keyboard permissions.
- No extra process-wide hooks: the existing UI-local `IMessageFilter` is explicitly removed in `Closed`. The new one-popup gate is a pure C# object with callbacks, not a Windows hook.

## Automated QA (new G21.1.2 targets — NOT yet tested on Windows)

The parent G21.1.1 actual Windows results **13/13 G211**, **27/27 G193**, **837/837 G9**, **789/0 C# smoke**, .NET build success remain the baseline.

- New **8 headless C# smoke contracts** test all five close reasons translate to `CloseCalled`; initial owner state; first picker acquisition; deferred second picker acquisition; pending retry only after Closed; new ownership; late-Closed isolation; page-switch cancellation. New desktop smoke target **797 checks / 0 failures**.
- Python gesture dispatcher and its curated suites are unchanged. Repeat **13/13**, **27/27**, **837/837** to ensure no regressions.
- `dotnet build apps/satou-desktop/Satou.Desktop.csproj`: expected successful build, prior unrelated `CS0649` may remain.
- This test coverage exercises **pure lifecycle policies**, not real WinForms dropdown mouse event delivery. Native acceptance still required.

## Owner Windows test commands (camera remains OFF)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/c16-g21-1-2-single-dropdown-lifecycle-hotfix

python -m unittest discover -s tests -p "test_c16_g211_mouse_dispatcher.py" -v
python -m unittest discover -s tests -p "test_c16_g193_mapping_runtime_optin.py" -v
python -m satou.control.gesture_qa_bundle_g9 --offline
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
```

Targets: G211 13/13; G193 27/27; curated 837/837; desktop smoke 797/0; desktop .NET build success. If a target fails, DO NOT test camera/desktop gesture; forward-fix. Never change the user's untracked files.

## Real UI acceptance (NO camera needed)

1. Start `.\Start-Capri-Full.cmd`, open Capri Settings → Gesture Mapping. Open `Aksi untuk pose` and click one option: the list must **close after selection**. Reopen then ESC: list closes. Reopen then click outside: list closes.
2. Open `Pilih pose`, then while it is open click `Aksi untuk pose`: old list must close before the new list opens; **no overlap**. Repeat 15–20 cycles.
3. Open a Gesture Mapping list, immediately click navigation **Teleport FX**. Old list must close and **must never remain** on top of Teleport FX standard native ComboBoxes, even after opening a Ribbons preset/FX list. Switch repeatedly between Gesture Mapping, Motion, Teleport FX and other tabs.
4. Minimize/hide/close Settings while list is open; no stranded native ToolStrip popup, no leftover click filter, no `ObjectDisposedException` in sanitized desktop errors. Test normal Settings dropdowns independently.
5. Saved pose/action changes should persist exactly as before. G20.2 Start modal opens only when explicitly clicked; camera remains OFF during UI-only tests.
6. After desktop popup is truly stable, optionally run an **explicitly approved** disposable gesture session and verify F12, STOP and UP-only release. Do not start the G21.2 Drag milestone before popup safety is accepted.

## Continuity / rollback

Owner's personal untracked files (`.env.backup`, `.env.backup-before-settings-fix`, `benchmarks/`, local JSON experiments, `tests/audio_manifest.*`, etc.) are untouched. No `git clean`, `git reset --hard`, force push or blanket stage. G21.1.1 is the known automated-QA-green comparison baseline if native UI still needs another small forward hotfix.

References: [Project status](PROJECT_STATUS.md), [Gesture tracker](C16_GESTURE_PROGRESS_TRACKER.md), [Roadmap](C16_G17_GESTURE_CUSTOM_ACTIONS_ROADMAP_20261127.md), [G21.1.1 QA](C16_G2111_QA_DISCOVERY_SMOKE_HOTFIX_20261127.md).
