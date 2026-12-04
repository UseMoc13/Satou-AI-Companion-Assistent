# S13 Avatar V7.9.5 — Hybrid Recall / Seated Hide / Faster Dangle Fall

Base: feature/s13-avatar-v7-9-5-hybrid-recall-fall-dangle (and ultimately V7.9.4).

## User-facing behavior

- Settings > Capri Pose > CAPRI RECALL LANDING gains Hybrid:
  each recall/summon selects Floating (50%) or Dock Perch (50%).
- Dock Perch remains attached to the moving/resizing Satou dock;
  if no dock/perch sprite is available, the selected Dock option falls
  back to Floating, not to an invalid seat.
- When Capri is already sitting on the dock, clicking the dock summon
  control hides Capri instead of triggering a recall-to-home loop.
  Right-click quick recall hide also works while seated.
- During the outgoing FX the dock perch remains visible until the avatar
  window is hidden; only then is the seated scene cleared. For unrelated
  scene poses the old StopScene() behavior is preserved.
- Falling accelerates at 2200 px/s^2 (previously 1150) and caps at
  1500 px/s (previously 850). Swept surface collision detection remains.
- While Capri Modern is actually falling, render the existing dangle.png
  clip, using the fall-start clock; a landing ends the effect automatically.
  Dragged dangle and floating/idle visuals remain independent.
- No form.png, disapires.png, Capri Rift, external visual assets or new
  tool/voice permissions are involved.

## Testing on Windows

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-5-hybrid-recall-stable
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Choose Hybrid in Capri Pose. Hide/summon repeatedly; inspect both
   destinations, their ribbon FX and lack of idle flashes.
2. While Capri sits on dock, click dock summon control: it should hide
   Capri. Summon again. Repeat using quick hide/right-click.
3. Drag dock while Capri is seated; she should follow and remain perched.
4. Change recall setting to Normal, release Capri above an empty part of
   desktop and check dangle appears during the faster fall, then changes
   to perch/idle at the correct surface without clipping through windows.
5. Test Floating lock, drag dangle, Eco/Static, dock orientation changes,
   perched Capri on window/taskbar, and multiple monitors.
6. Test startup with StartVisible true and false; ensure Hybrid choice
   remains saved after restart.

Compilation and interactive Windows acceptance have not been performed
in the authoring runtime; do not merge without passing those checks.
