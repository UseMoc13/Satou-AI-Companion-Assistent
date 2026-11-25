# Avatar V7.9.4 — Recall landing to dock or floating

Base: feature/s13-avatar-v7-9-3-ribbons-advanced-settings.

## Goal

When Capri Modern is summoned/recalled through the dock, do not first
render an idle falling sprite. Pick a saved landing preference:

- **Dock** (default): use the native perch clip on the dock's upper edge,
  register a dock-local seat anchor, and follow dock moves/resizes.
- **Float**: hover around 70px above the dock, hold the existing persistent
  floating lock instead of starting gravity.
- **Legacy**: preserve previous spawn location and BeginFall behavior.

If the dock perch is unavailable or its bounds cannot support a seat,
Dock falls back to Float. Other character packs and non-Modern Capri
retain the original behavior. This affects dock recall/summon, not random
scene teleports or quick hide.

## Implementation

- BehaviorPreferences: CapriRecallLanding string; strict allowlist
  dock/float/legacy, persisted to local avatar preferences with migration
  for older files.
- Settings > Capri Pose: Posisi setelah Recall dropdown near teleport FX.
- AvatarForm.ApplyRecallLanding: chooses the destination before starting
  RecallIn/SummonIn visual transition to avoid a spurious idle frame.
  Dock perch reuses SetScenePose, MarkPhysicsSeat and existing
  FollowDockSeat callbacks. Floating reuses CapriGravityMotion.LockFloating.
- Startup Shown handler no longer forces BeginFall over dock/floating landings.
- Pure geometry policy computes safe dock seat and floating location.
- Desktop smoke tests assert mode validation, migration, persistence and
  placement calculations.

No changes to the Ribbons renderer, tool access, voice or LLM.
Canceled form.png, disapires.png and Capri Rift remain unused.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-4-recall-dock-landing
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Test Settings > Capri Pose > Posisi setelah Recall with Dock, Float,
and Legacy. For Dock, summon, recall from far away, move/resize the dock
while Capri is seated, and test dock near monitor corners. For Float,
confirm Capri stays above the dock without dropping and can still be
dragged. Check recall-hide, ribbons, Multi-monitor/TopMost, no idle flash,
and that settings persist after restart.

Windows build and interactive GUI acceptance remain to be run by user.
