# S11-D3C8 — Live Capri Pose Calibration and Surface-aware Drag

Baseline: user Windows D3C7 log confirms 349 smoke tests, a successful Windows build and working voice startup. D3C8 requires independent Windows verification.

## Settings > Capri Pose

- Three independent size percentages (50–150%, default 100%) for perch, laydown and sleep. The original PNG aspect ratio remains intact; idle and walking size still use the global avatar height. The transparent viewport accommodates the largest configured pose.
- Four independent position profiles, each with X and Y offsets from −200 to +200 desktop pixels: perch/taskbar, laydown/taskbar, perch/window, laydown/window. Positive X moves right; positive Y moves down. Defaults are zero, preserving D3C7 positioning. Changes are persisted locally and apply to the active supported pose and future manual/ambient surface teleports.
- Preview buttons for all four surface actions plus sleep. Settings must be open and Capri Desktop visible, with idle voice state; surface previews respect the no-teleport toggle and valid-window selection. Sleep preview uses the sleep clip rather than inheriting a seated sprite. Reset pose restores 100% and zero offsets without altering other preferences.
- Large offsets can intentionally move art offscreen; use dock recall or reset if necessary. Move the Settings panel away from the preview target. Pose expiry is held while Settings is visible so calibration can be tested; other scene behavior still follows its existing safeguards.

## Drag behavior

On mouse down, capture the actual supporting application's rectangle (HWND) or the bottom taskbar rectangle, and the current calibrated body contact height relative to its top edge. Read the live supporting window geometry as the drag continues. The support test uses the body's horizontal center and a 28-pixel tolerance on each ledge boundary and on the vertical contact band. This is not the transparent form perimeter: a wide transparent canvas may extend past a title bar while the body is still supported.

Sliding along the actual app's top edge keeps the seated/lying pose and window-follow anchor. Dragging beyond the left/right endpoint or more than the tolerance vertically (up or down), or losing the source window, latches dangle for the rest of the drag; release becomes idle at the current position. Idle drag continues using dangle and facing remains unchanged. Geometry-only window access; no window content, screenshot, or activation is added. Near-maximized/fullscreen and near-top windows remain excluded by the existing placement policy.

## Windows acceptance

    git fetch origin
    git switch --track origin/feature/s11-d3c8-pose-calibration
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python main.py --voice --avatar

After launching, open Settings > Capri Pose. Preview taskbar perch, vary Y by +10 px, verify the body moves downward directly. Test the other three location profiles independently; try 80%, 100%, and 120% for each size. Confirm reset and settings persistence across restart. Close Settings and slide perch/laydown horizontally along a nonmaximized window; drag past each end and up/down away from the ledge, verifying dangle appears while held and idle on release. Move or close the supporting window. Repeat on taskbar and recheck walking/vertical facing, recall, chat and voice.

Eight new portable policy checks are included. No Windows build or visual execution of D3C8 is claimed here. Original Capri assets remain local, under the upstream project's license and attribution: https://github.com/lachydotmcg/capri-desktop.
