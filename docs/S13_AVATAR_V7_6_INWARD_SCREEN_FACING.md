# Avatar V7.6 — Automatically face inward on taskbar and dock

Base V7.5 commit: `35c2e149c4eda0878807a968958858fae0d28efa`.
Branch: `feature/s13-avatar-v7-6-inward-screen-facing`.

## Owner clarification

The V7.5 direction controls work, but the requested *automatic*
behavior was spatial, not simply inheriting the previous direction:

- Capri seated on the **left half of the screen** should face **right**.
- Capri seated on the **right half of the screen** should face **left**.
- This applies to **Satou dock and Windows taskbar** perches.
- A dragged dock should change the heading when it crosses the
  monitor midpoint **without dislodging the avatar or changing glitch**.

## Changes

`CapriPerchFacingPolicy.ResolveForScreenSeat(mode, monitorBounds,
seatedCenterX, prior)` is a pure policy using actual monitor *screen*
bounds. In mode 0, it chooses +1 (right-facing) on the left half and -1
(left-facing) on the right half. The 16px tolerance around the midpoint
holds the existing direction to avoid flickering when dragging a dock
back and forth around screen center. Bounds may have negative X for
multi-monitor desktops. Invalid bounds preserve the prior heading.

Settings → Capri Pose now labels the first option for **Arah duduk di
taskbar** and **Arah duduk di dock** as **"Otomatis ke tengah layar"**.
The two manual overrides remain "Selalu hadap kiri" and "Selalu hadap
kanan." Note: mode 0 **now means inward Auto** (previously it meant
"Ikuti arah duduk umum"). Existing saved 1/2 overrides continue
unchanged; saved 0 entries automatically gain the intended behavior.
The general perch-facing setting still governs other surfaces. Window
seat edge and heading rules from V7.3 remain unchanged.

`AvatarForm` resolves this orientation from the current monitor at:
- initial dock/taskbar landing (`SetScenePose`),
- live Settings changes,
- every dock Move/Resize (`FollowDockSeat`),
- periodic taskbar support checks,
- release after sliding along a supported dock/taskbar ledge, and
- pose scale/offset calibration.

The avatar's screen center determines the side; dock monitor detection
uses `Screen.FromRectangle(dock.Bounds)`, while taskbar uses the
avatar's actual `Bounds`. Sprite choice still uses the V7.4 native
`perch_flipped`, blink/talk/glitch source and renderer transform.

When Capri slides along a dock while grabbed, its local X anchor is
re-based on release so the next follow tick will not snap it back.

## Required Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-6-inward-screen-facing
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In **Settings → Capri Pose**, choose "Otomatis ke tengah layar"
for both surface options.

- Seat Capri on the **left side** of taskbar → **faces right**.
  Slide to the right side and release → **faces left**.
- Seat Capri on dock and drag the **dock** from left across the center
  to the right → Capri follows the same dock-relative seat position,
  turns from **right to left**, and blink/glitch match the heading.
  Move back across center → turns back toward right.
- Near the exact center, facing should not rapidly jitter from tiny
  pixel movements. Verify the 16px midpoint hysteresis.
- Change Dock/Taskbar choice to **Selalu hadap kiri/kanan** while
  perched → that choice wins over automatic positioning.
- If using multiple monitors, move the dock to the other display
  and verify it faces inward toward **that monitor's** center.
- Reconfirm V7.5 idle glitch shadow continuity, V7.4 native
  sprite assets and dock lock, V7.3 window move/resize/minimize
  and V6 floating lock.

Added focused smoke assertions for left/right, manual overrides,
midpoint hysteresis and negative-coordinate secondary monitors.
**No .NET build, smoke run, or live WinForms acceptance was performed
by the assistant.** The user must verify on Windows before merge.
