# Avatar V7.9 — Energy Ribbons

Base: feature/s13-avatar-v7-8-1-capri-rift-settings-preview.

## Mechanism

The upstream Capri Desktop teleport uses a three-stage sequence: gather into
a ribbon ball, six strands fly to the target, then reform at destination.
New CapriRibbonsFx.cs is an original procedural approximation of that sequence.
It does not copy image assets, form.png, or disapires.png.

Integrated into DockTransitFx, DockTransitPolicy and the shared Capri effects
selectors in Settings > Capri Pose, Capri and Appearance. The existing
capri-rift, capri-glitch and electric effects are unchanged; electric remains
the default. Smoke harness tests validity, visibility and transparent ending.

Important: this version reproduces the ribbon overlay concept, not upstream
body capture or sprite-based form animation. The Satou avatar's existing
hide/show state machine still owns sprite handoff.

## Windows test

git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-energy-ribbons
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri

Select Capri Ribbons in Settings > Capri Pose, set scope to All and use
Uji efek (teleport acak). Test recall/hide/summon and normal scene teleport.
Verify no opaque rectangle, final pose, colors, intensity, short and long
travel distances, and proper cleanup.

Windows compilation and visual acceptance are pending; do not merge until tested.