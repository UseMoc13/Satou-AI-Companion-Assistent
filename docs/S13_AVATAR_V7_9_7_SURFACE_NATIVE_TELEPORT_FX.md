# Avatar V7.9.7 — Surface-native teleport transitions

Base: feature/s13-avatar-v7-9-6-random-surface-floating-events

## Asset audit (upstream)
Assets identified from the Capri desktop repository:
https://github.com/lachydotmcg/capri-desktop

- perch_leave.png and perch_leave_flipped.png: 12 frames at 15 FPS
- perch_arrive.png and perch_arrive_flipped.png: 14 frames at 15 FPS
- perch_glitch.png and perch_glitch_flipped.png: 10 frames at 15 FPS
- laydown_leave.png and laydown_leave_flipped.png: 12 frames at 15 FPS
- laydown_glitch.png and laydown_glitch_flipped.png: 10 frames at 15 FPS

The upstream animation table in site/home.js records these frame counts.
There is no laydown_arrive.png in the supplied upstream asset set. It
is not fabricated. A short laydown_glitch may play at arrival instead.

The original Capri assets and motion are subject to their existing
noncommercial license and attribution. Prior third-party notice:
docs/S13_AVATAR_V7_9_2_RICH_CAPRI_RIBBONS.md.

## Native source and destination routing

- Depart from perch -> native perch_leave, facing-aware.
- Arrive on perch -> native perch_arrive, facing-aware.
- Depart from laydown -> native laydown_leave, facing-aware.
- Arrive on laydown -> native laydown_glitch as optional reform
  accent, with a normal laydown pose after the transit finishes.
- If a leave/arrive strip is absent or invalid, the optional matching
  glitch strip is used if available; otherwise the normal ribbon/opacity
  transit proceeds without throwing.
- Source pose and facing are captured before StopScene. Destination
  clip and facing are selected independently. Optional _flipped strips
  are selected via CapriPerchFacingPolicy; the existing GDI flip is
  still applied to match the user's art orientation.
- Leave frames are sampled in the gather phase (first 27%); arrival
  frames in the reform phase (final 22%). Both share the same
  Capri Ribbons overlay timeline instead of extending the teleport.
- Previously existing V7.9.6 random windows/taskbar/monitors/floating
  and V7.9.5 recall dock hide are unchanged.
- No form.png, disapires.png, Capri Rift or external sprite downloads.

## Windows validation

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-7-surface-native-teleport-fx
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Enable Capri Modern, Capri Ribbons, Master Random Events, Teleport.
Set event landing weights to select perch/laydown and ensure eligible
windows/taskbar are present. Check:

1. Depart while perched: perch_leave before ribbons and perch_arrive
   on arrival if landing to perch, with no intermediate idle flash.
2. Depart while lying: laydown_leave; laydown_glitch if arriving in
   laydown. No nonexistent laydown_arrive is requested.
3. Facing left/right: original _flipped art where available, no wrong
   orientation or sprite pivot jump, including taskbar on monitor two.
4. Check generic idle -> floating, dock recall, seated hide, falls,
   manual drag, interrupted teleports and static mode.
5. Deliberately remove an *optional* source sprite in a test pack:
   teleport should still complete via glitch or normal FX.

Build/smoke and live visual acceptance have not been run on the Windows
host and must be verified before merging.
