# Avatar V7.9.3 — Capri Ribbons Advanced Settings

Base: `feature/s13-avatar-v7-9-2-rich-capri-ribbons`.

## Features
- **Settings → Capri Pose → Capri Ribbons · Advanced** includes a preset selector and eight numeric controls.
- Presets: Soft, Balanced (default), Wild, Capri-like, Custom. Changing any parameter manually switches to Custom; choosing a preset populates the controls.
- Thickness (2–16), width variance (0–100), curvature (0–100), jump (0–100), jitter (0–100), twist (0–100), strand count (4–12), and white flecks (0–100).
- Animated trajectories mix smooth arches, traveling fine waves, and bounded localized hops.
- Each teleport receives a fresh random seed, so paths vary between teleports while the current animation remains continuous and avoids flickering. Different strands take different routes; the curve remains continuous from the source to the target.
- Transparent ARGB overlay and V7.9.1 pose/visibility handoff remain unchanged. Geometry remains bounded with overlay padding 280 and pre-existing 6M-pixel surface limit.
- Existing presets and settings are preserved in behavior-preferences.json. Pre-V7.9.3 configurations acquire safe ribbon defaults without resetting unrelated pose and avatar settings. The previously removed Capri Rift is not reintroduced.

## Source credit and usage
Required Notice: Copyright 2026 Lachy (https://github.com/lachydotmcg)
Required Notice: Anyone who uses Capri's code, art, animations or any of its other assets must credit the Capri project (https://github.com/lachydotmcg/capri-desktop). Capri's art and animations are by her artist, who prefers to stay private. Parts made by others keep their own licences, listed in its README.

The visual movement concept was adapted from https://github.com/lachydotmcg/capri-desktop. Upstream is PolyForm Noncommercial 1.0.0; this branch is for noncommercial personal development. No `form.png` or `disapires.png` is reintroduced.

## Owner testing (Windows)

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-3-advanced-ribbons-settings
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Close existing Satou process before starting. In Capri Pose, select Capri Ribbons, scope All and run the random teleport preview. Compare Soft and Wild; set Jump, Curve and Thickness to contrasting values; confirm changing numbers selects Custom. Restart Satou and verify settings persist. Test crossing monitor edges, short and long recall, no white rectangles, no residue, and normal seating, floating, and voice operation.

**Not yet verified:** Windows build, smoke test, GUI appearance, and rendered motion must be confirmed on the owner's device.
