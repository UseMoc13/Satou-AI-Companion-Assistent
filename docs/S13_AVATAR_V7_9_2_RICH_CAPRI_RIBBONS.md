# Avatar V7.9.2 — Rich Capri Ribbons

Base: `feature/s13-avatar-v7-9-1-ribbons-runtime-fix`.

## Source attribution and license

Required Notice: Copyright 2026 Lachy (https://github.com/lachydotmcg)
Required Notice: Anyone who uses Capri's code, art, animations or any of its other assets must credit the Capri project (https://github.com/lachydotmcg/capri-desktop). Capri's art and animations are by her artist, who prefers to stay private. Parts made by others keep their own licences, listed in its README.

The motion and composition ideas were adapted from `app/Ribbons.cs` in
https://github.com/lachydotmcg/capri-desktop, which uses
**PolyForm Noncommercial License 1.0.0**:
https://polyformproject.org/licenses/noncommercial/1.0.0

This is for noncommercial personal project development. Do not assume
commercial redistribution rights. No original pixel art, `form.png`, or
`disapires.png` is included in the new renderer.

## Changes

- Thick, tapered and twisting red/pink ribbons with alternating green
  accents, increased width in motion and a larger spiral bundle.
- White flecks ride the thick strands, rather than appearing as thin lines.
- Retains the already-working gather/travel/reform timeline and native
  transparent overlay without changes to voice, tools, gravity or seating.
- Keeps six strands, frame-time control and existing settings for line
  width and intensity. No extra Windows or network permissions.
- Overlay padding enlarged to hold the fuller shapes; the six-million-pixel
  bounded-overlay safety rule remains in place.

## Acceptance on Windows

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-2-rich-capri-ribbons
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In Settings > Capri Pose select Capri Ribbons, scope All, normal speed,
medium or high intensity, and line width 5–7. Click the teleport preview,
then test hide/summon from the dock, long-distance recall, topmost and
perching. No runtime GUI/build result is claimed by this commit.
