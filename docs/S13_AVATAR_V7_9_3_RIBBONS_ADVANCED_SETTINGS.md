# S13 Avatar V7.9.3 — Capri Ribbons Advanced Settings

Based on the visually accepted V7.9.2 Rich Capri Ribbons; independent branch.

## Controls (Settings > Capri Pose)

Preset: Soft / Balanced / Wild / Custom. A manual numeric edit makes the preset Custom.

- Thickness: 2–16 (default 7)
- Thickness Variance: 0–100 (45)
- Curve Amount: 0–100 (65)
- Jump Amount: 0–100 (35)
- Jitter Amount: 0–100 (28)
- Twist Amount: 0–100 (55)
- Ribbon Count: 4–12 (6)
- Fleck Density: 0–100 (60)

These parameters are stored in workspace/avatar/behavior-preferences.json
under TransitRibbon... properties. Previous JSON documents migrate to the
new defaults without removing other avatar preferences; max safe JSON size
is now 8192 bytes. Invalid/unknown preferences remain rejected.

The procedural renderer combines a smooth anchored curve with seeded,
time-varying noise and a travelling localized jump pulse. Thickness is
irregular along each strand, the twist phase evolves, strands have different
weights, and white flecks follow the ribbons. Control values affect the
very next teleport, not the avatar's static idle pose. The renderer remains
in the click-through, no-activate, alpha-blended native overlay. Wild
strands and path displacement are bounded to avoid clipping.

## Safety / compatibility

Do not reactivate form.png, disapires.png or the discarded Capri Rift.
Preserve existing classic, electric and glitch styles, gravity, window
follow, seat, facing, dock, and voice. The noncommercial Capri motion
reference and original-required attribution remain documented in
docs/S13_AVATAR_V7_9_2_RICH_CAPRI_RIBBONS.md.

## Windows validation

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-3-ribbons-advanced-settings
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In Settings > Capri Pose select Capri Ribbons and click Uji efek
(teleport acak). Compare Soft vs Wild, modify Jump and Curve manually,
then check Custom is selected. Restart and confirm persistence.
Test dock summon/hide, scene teleport, another character pack, multiple
monitors and transparent overlay cleanup.

Windows build and visual acceptance are not run in the authoring environment.
