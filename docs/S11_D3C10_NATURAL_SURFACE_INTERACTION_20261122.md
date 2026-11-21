# S11-D3C10 — Natural Surface Interaction

Base: D3C9 (user verified 364 smoke checks and Windows build).
Capri Desktop only.

- Explicit left-button drag and release near a normal window top or bottom taskbar
  arms a local dwell (default 2 seconds, configurable 1–10). Random seated/lying,
  sit only or lay only; enable/disable in Capri Pose. Ambient master switches
  are not needed for this explicit interaction. Drop uses actual nearby
  ledge, not the randomized ambient destination; respects window inset,
  orientation and surface offsets.
- No snap during drag. Dwell cancels if the avatar is moved, voice starts,
  manual action/recall occurs, settings or chat is opened, static mode is
  selected or support is no longer valid. No teleport FX for direct drop.
- Normal top-edge windows and partial upper sprite overflow permitted.
  Maximized/fullscreen/minimized or otherwise ineligible windows excluded.
- Wake is rendered at the shared upright pivot, correcting the 21 native
  pixel vertical discrepancy without using sleep size calibration.
- Actual avatar TopMost is temporarily false while resting on an app window,
  including seated sub-emotes. The saved user preference is independent;
  restored on detach/end/recall. Taskbar poses and dock preference unaffected.

## Verify on Windows
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar

Expected smoke count: 372 (eight additions; two prior headroom assertions updated).
Actual build/run not yet verified. Test drop near window top and taskbar,
drop in free space, re-drag before dwell, moving/closing target while waiting,
top-edge window, switching apps while resting, detaching and dock recall,
saved Always On Top off/on, and standalone wake at several avatar scales.
