# S11-D3C9 — Random scene control

Base: S11-D3C8 pose calibration. Visual-only changes for Capri Desktop.
Existing preferences migrate with their other values unchanged; master
random events, window scanning and autonomous teleport retain opt-in gates.

## Settings
- Capri Pose: separate window inset (0–400 px, defaults perch 100 and laydown 160)
  and facing mode (random, toward center, away from center, left, right, keep).
  Inset is measured from the visible horizontal ledge to the pose anchor,
  not the full transparent form; narrow ledges reduce the effective inset.
  X/Y calibration and individual pose scales remain supported.
- Manual surface preview, ambient perch/laydown and random teleport landings
  choose a random eligible window and random anchor, or a random taskbar X.
  Automatic window actions still require the window-perch toggle. Explicit
  preview remains available; no new OS/tool permissions are introduced.
- Random Events: separate weights for idle/skip, glitch, dance, sleep, perch,
  laydown, teleport; and independently idle, glitch, dance, sleep, perch,
  laydown after random teleport. Zero excludes an option, positive weights
  are relative to eligible total, all zeros select idle. If no usable rest
  surface exists, a standalone teleport can land idle instead.
- Frequent glitch, random walking and random turn have additional independent
  0–100% per-timer opportunity chances, default 100. Ambient glitch is a
  separate weight from the frequent timer.
- Wake uses global avatar height, not sleep calibration. Matching seated
  wake/glitch retains perch scale. Direct pose preview and dock teleport
  retain their purpose; landing weights are for random teleport only.

## Windows verification
Run dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
and dotnet build apps/satou-desktop/Satou.Desktop.csproj.
Then run python main.py --voice --avatar. Use nonmaximized windows;
preview both poses repeatedly; adjust inset and facing while resting;
test each landing weight alone, all-zero weights, timer chances 0/100,
and sleep scale 50% with wake at global scale. Check settings survive
restart and drag detaches outside the real ledge as before.

The smoke checks were added to source; actual Windows build/runtime
verification is pending.
