# H36-B0.1 — WinForms cascade menu disposal reentrancy (2026-11-29)

## Owner reproduction and root cause

Owner Windows: Python H36 13/13 PASS, preference smoke 7/7 PASS, but real Start-Capri-Full encountered Satou UI error, followed by broken Avatar IPC and cancelled voice startup.

The supplied desktop-errors.log contains **two distinct failure periods**: historical Nov 27 `ToolStripDropDown` errors from SettingsForm.CapriMappingPopupChoice; and **Nov 29 23:08:14–23:09:49 WIB** `System.ObjectDisposedException` naming `Satou.Desktop.AvatarCascadeMenu` through `ToolStripManager.ModalMenuFilter.ProcessActivationChange`, `ContextMenuStrip.SetVisibleCore` and `OnItemClicked`.

In `AvatarForm.OpenHoldMenu`, the handler for `popup.Closed` synchronously called `popup.Dispose()` while the native WinForms menu manager still used its HWND. In `AvatarCascadeMenu`, a submenu `Click` handler synchronously called `Close()` inside ToolStrip's mouse-up / auto-close flow. These are native UI lifetime races, not Python audit, TTS, Groq or Agent Desktop CLI failures.

## Fix

1. Post cleanup on the captured WinForms SynchronizationContext after `Closed`; fallback to owner `BeginInvoke` if available. Never dispose a shown dropdown synchronously in the Closed event.
2. Close prior active menus and during form teardown instead of directly disposing visible menus.
3. Remove explicit `Close()` from submenu and Close-row clicks. Let `AutoClose` handle native dismissal; post guarded actions back to owner UI after the click returns, rechecking availability. No dispatcher => no action.
4. Preserve radial fallback, 480ms hold threshold, menu visuals, existing Python one-shot approval, all .env and user data.

## QA and limitations

Existing Windows/Ubuntu Python 141 tests and WinForms compilation do not reproduce an interactive modal-menu lifetime. The exact native mouse/hover/close acceptance remains OWNER PENDING.
Owner should test repeat open/close, hover submenus, ESC, close row and Tool Palette approval, while checking only fresh timestamps in desktop-errors.log. Keep PR #73 Draft until native acceptance.
Fallback if necessary: Settings → Appearance → Menu Klik Kanan Tahan → Menu Radial / Lingkaran. This is a UI-only rollback, not an AI permission change.
