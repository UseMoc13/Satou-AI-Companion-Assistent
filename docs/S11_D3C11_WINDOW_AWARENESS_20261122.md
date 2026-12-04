# S11-D3C11 — Window Awareness

Base: D3C10b hold-to-rest.

- Always on Top is once again strictly the user's saved setting in every pose.
- A resting avatar remembers the supporting HWND and the horizontal position
  as a fraction of that window's width. Moving or resizing the supporting
  window updates the avatar's screen position, with configured margins and Y
  calibration preserved. Sliding the avatar manually updates that fraction.
  Follow checks are throttled to approximately 120 ms in Balanced mode; Eco
  may be slower. No window titles, text, screenshots or input simulation.
- If a different foreground maximized/borderless fullscreen application on
  that monitor covers the avatar, suppress avatar opacity while retaining its
  HWND, pose, facing, location and remaining pose duration. The animation
  timer continues so restoration does not require a user click. No change to
  actual TopMost or the persisted preference; no periodic topmost reordering
  while suppressed. Normal foreground windows and other-monitor fullscreen
  apps do not trigger this visual suppression. Exclusive fullscreen behavior
  depends on Windows/display mode and requires manual testing.
- If the supporting window is minimized/maximized or temporarily has no valid
  ledge, suspend the visual pose and resume when restored. If closed, release
  the attachment and return to dock. Explicit summon via dock can recover a
  suppressed avatar. Taskbar/dock behavior and hold-to-rest are retained.

## Windows verification
git fetch origin
git switch --track origin/feature/s11-d3c11-window-awareness
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar

Expected 379 smoke checks (6 new; topmost assertion updated). Windows build
and live behavior not run here. Test moving/resizing supported windows,
maximizing or fullscreening another window on same and different monitors,
Alt-Tab back, owning window minimize/restore, drag to a new anchor, dock
recall while suppressed and both user topmost preference values.
