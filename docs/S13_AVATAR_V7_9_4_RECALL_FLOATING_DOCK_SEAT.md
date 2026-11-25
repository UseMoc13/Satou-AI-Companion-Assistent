# Avatar V7.9.4 — Recall landing (floating / dock-top seat)

Base: feature/s13-avatar-v7-9-3-ribbons-advanced-settings.

## Goal

On summon / recall via the dock, Capri Modern can either stay in place
as a gravity-locked floating avatar or arrive already perched on the
dock. The setting is opt-in, and the previous gravity behavior remains
the default for existing configurations.

## Setting

Settings > Capri and Settings > Capri Pose > Posisi setelah summon / recall

- Normal: existing gravity-fall behavior (default, backward compatible)
- Floating: use the existing CapriGravityMotion.LockFloating() to prevent
  an immediate fall after arrival. Future explicit drag / teleport can
  release the floating lock.
- Dock Seat: use CapriDockSeatPolicy.TryFollow() to calculate a dock-top
  perch location, install native "perch" sprite *before* the recall fade,
  stop gravity, and attach the seat to the existing dock Move/Resize follow.
  The perched pose remains until an explicit pose change or obstruction,
  rather than expiring under the ambient-perch timer. If the dock, native
  perch sprite, or geometry is unavailable, fall back to locked Floating.

Dock Seat requires Capri Modern and enabled physics. Classic and non-Capri
packs retain their pre-existing behavior. The option applies to summon
and recall, not to random scene teleports.

## Compatibility

- No edits to Energy Ribbons / CapriRibbonsFx; the existing
  SummonIn/RecallIn overlay continues to animate from dock to avatar.
- Scene seating, shadow, glitches, character facing, gravity physics and
  permission boundaries are otherwise unchanged.
- "keepHidden" is an optional SetScenePose argument used only by recall
  to avoid flashing idle/perch frames before the entrance effect.
- BehaviorPreferences migrates missing CapriRecallLanding to "normal".
- The discarded Capri Rift, form.png and disapires.png are not restored.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-4-recall-floating-dock-seat
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Set Settings > Capri Pose > Posisi setelah summon / recall:
1. Floating, then recall and verify Capri hovers above the desktop
   without a gravity drop until another explicit motion action.
2. Dock Seat, then recall and verify Capri perches on top of the dock,
   follows its move and resize, and faces into the monitor.
3. Toggle dock compact/collapsed and move dock across the monitor;
   if it becomes too narrow for a stable seat, fallback behavior must
   remain safe. Test both visible-avatar Recall and hidden-avatar Summon.
4. Compare original Normal; then restart and check the setting persists.
5. Test Capri Ribbons summon/recall, voice, multitasking and window seat.

Windows .NET compilation and GUI visual acceptance must be performed
on the owner's PC; they have not been run in the authoring environment.
