# S13 Avatar V7.9.5 — Hybrid Recall and Falling Dangle

Base: feature/s13-avatar-v7-9-4-recall-landing-modes.

## Changes

- Settings > Capri Pose > Recall Landing adds Hybrid. Each summon/recall
  samples the existing local scene RNG and chooses 50% floating and 50%
  dock perch when dock/clip/physics support it. Invalid dock falls back
  to floating. This does not trigger any AI or tool permissions.
- When Capri is perched on Satou dock, pressing the dock summon button
  hides the avatar directly instead of treating its seated offset as an
  away-from-home recall. While fading/hiding, the perched sprite remains
  visible until hidden; this prevents an upright idle flash. Right-click
  hide uses the same preservation.
- Gravity acceleration increases 1150 -> 2200 px/s² and terminal speed
  850 -> 1500 px/s. All existing ledge collision checks remain active.
- During free fall, Capri Desktop Modern plays existing dangle.png, with
  elapsed time aligned to the beginning of the fall. Drag dangle still
  follows its existing logic. Micro-glitch does not override falling art.
  Landing clears the falling epoch and restores the new pose.
- Other models, stationary/float poses, voice and Ribbons FX are unchanged.

## Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-5-hybrid-recall-fall-dangle
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In Settings > Capri Pose select Hybrid. Hide and summon repeatedly;
confirm both floating and dock perch occur, not necessarily alternating.
When seated on dock, click the dock button once and confirm Capri hides,
then click again and confirm she comes back. Repeat right-click hide.
Confirm the upright idle sprite does not flash during the exit.

Switch to Normal landing. Summon/drag Capri high above the desktop or a
window: she should fall substantially faster, display dangle.png while
falling and return to perch/idle on landing. Verify no dangle remains while
floating, seated, speaking or after landing. Check dock movement and
multi-monitor positions.

Windows compilation and GUI acceptance are pending owner testing.
