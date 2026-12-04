# Avatar V7.9.4 — Recall Landing Modes

Base: feature/s13-avatar-v7-9-3-ribbons-advanced-settings.

## Behavior

A new persisted setting, CapriRecallLandingMode, is available in
Settings > Capri Pose > CAPRI · RECALL LANDING.

- Normal (default): legacy HomeLocation plus gravity; no change for existing users.
- Floating: after summon/recall Capri appears hovering just above the dock.
  Uses existing CapriGravityMotion.LockFloating() until next explicit action.
- Dock Perch: Capri immediately appears in the native perch pose directly
  over the dock's top ledge, with stable dock-local X anchor and follow-on-move.
  Does not expire via the normal timed random-scene perch duration.

Only Capri Desktop Modern when its physics is enabled uses the new
landing modes. Other models and Capri Classic keep their original behavior.

If dock is unavailable or there is no valid perch art/geometry, Dock Perch
falls back to Floating; no phantom unsupported seat is created.

## Implementation and regression risks

- Destination/pose selected while avatar is hidden, before the entrance
  FX is drawn, avoiding an idle flash or a second teleport after reveal.
- Does not change the Capri Ribbons renderer, settings, or voice pipeline.
- Dock seat uses CapriDockSeatPolicy.TryFollow and a persistent local X;
  FollowDockSeat handles movement/resizing.
- During startup, the Shown handler does not forcibly BeginFall when the
  recall operation already installed a floating lock or a seated pose.
- Normal preserves prior gravity mechanics; fall, manual drag, scene
  movement, character switch and window-occlusion release remain unchanged.

## Test on Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-4-recall-landing-modes
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Settings > Capri Pose:
1. Select Floating, hide Capri, click summon; she should appear above dock
   and remain hovering with bobbing instead of falling.
2. Select Dock Perch, hide/summon or recall from a moved-away location;
   she should appear seated *before* the FX ends, no idle flash.
3. Drag/resize/move the dock while Capri is seated. She must follow
   without changing to standing idle. Check both dock orientations.
4. Try top/bottom dock edges, multiple monitors, and a small dock.
5. Select Normal and verify original gravity/seat behavior.
6. Verify the selected mode persists across application restart.
7. Run regular ribbon teleport, voice, taskbar/window seating and
   dragging regression checks.

Windows compilation and live visual acceptance are pending; smoke tests
are checked into the branch but need to be run on the owner's PC.
