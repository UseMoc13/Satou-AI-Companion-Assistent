# S11-D2A0.5 — Dock nameplate crash repair, compact label, safe avatar summon

## Bug report
Automated settings smoke test (93) and desktop build passed, but opening the
runtime raised an unhandled System.ArgumentException ("Parameter is not valid")
from System.Drawing.Graphics.DrawString in DockNameplate.OnPaint. Runtime paint
must be validated in addition to configuration serialization.

## Fix
- Stop disposing the previous shared WinForms Font immediately on each
  re-layout; cached fonts remain alive until the dock is disposed.
- DockNameplate now uses a newly owned Font per paint with TextRenderer rather
  than Graphics.DrawString. Rotated text is rendered to a tiny opaque bitmap,
  then drawn with the orientation transform, safely restored in finally.
- Unexpected GDI+ ArgumentException/ExternalException are caught at the
  nameplate boundary and reported through Debug.WriteLine, so a transient
  font/bitmap issue does not take down the desktop companion.
- Added optional dedicated Windows WinForms renderer smoke test in
  apps/satou-dock-render-smoke (54 render combinations) to complement the
  cross-platform preferences tests. A full user visual test still matters.

## Name options
- Default label is first word of the active visual character pack:
  "Capri Desktop" -> "Capri". Full model name and custom name are available.
- Rename affects visual dock text only; the local LLM identity, personality,
  memory and visual pack metadata do not change.
- Custom name is <=32 characters, allowing Unicode letters/digits, spaces,
  period, dash and underscore; invalid/control text is not persisted.
- Vertical text can rotate ±90° or be stacked: C / a / p / r / i.
  Stacked mode uses tight line-height and keeps combining marks intact.
  Long stacked names get a compact ellipsis rather than escaping the plate.

## Smart spawn
- Settings > Desktop Dock > Area spawn avatar: Auto / Above / Below / Left /
  Right. Auto starts Above for horizontal dock and Left for vertical dock.
- DockSpawn.Resolve checks the selected display's WorkingArea and tries
  alternatives if the preferred side would be offscreen. If no full side
  fits, clamp to the available work area and minimize overlap with the dock.
  Coordinates may be negative on a secondary monitor. If avatar dimensions
  exceed the working area, a full fit is geometrically impossible; changing
  avatar size or display scale is needed.
- Recall and Summon use the same spawn resolver. Changing orientation or spawn
  while avatar is docked relocates it; a freely dragged avatar stays free.
- Preferences are backward compatible; no changes to audio, AI or permissions.

## Commands on Windows
```powershell
git pull origin feature/s8-3-supertonic-local-backend
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```
The first suite targets 112 preference/layout/placement checks. The Windows
render smoke targets 54 combinations (3 themes × 2 orientations × 3 layouts ×
3 text modes). On the live desktop test F9/mic chat, app shutdown, both
rotations, stacked letters at 85/100/140/180, name rename, and spawn at
each corner across multiple monitors. No Windows build was available in the
authoring environment; local execution is still required.
