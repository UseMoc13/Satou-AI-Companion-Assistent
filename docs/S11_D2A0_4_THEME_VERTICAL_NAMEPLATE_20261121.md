# S11-D2A0.4 — Visual Theme Isolation & Rotated Vertical Nameplate

Following owner screenshots of Cyberchip still showing Capricorn-pink
decorations and an overly wide vertical nameplate. This patch retains the
existing S11-D2A0.3 Normal, Compact and Collapsed behavior.

## Implementation
- New immutable `DockVisualStyle` palette. ALL shell color roles, rails,
  traces, nameplate, metallic contacts, button fills, hover and borders use
  theme-scoped colors. Capricorn is pink/crimson/plum; Cyberchip uses cool
  teal/cyan only. The status indicator remains activity-based.
- `DockNameplate` custom-painted control replaces the horizontal `Label`.
  Its text can rotate -90° (bottom to top, default) or +90° (top to bottom)
  using Graphics transforms, a centered, clipped no-wrap string and safe
  name tooltip. The nameplate is still draggable unless dock position locked.
- Vertical geometry preserves the same semantic order as horizontal:
  drag, status, name, menu, summon, collapse. The vertical normal name uses
  42×128 design units; vertical normal width is 90 units rather than 180.
  Compact width is 82 units. All user scale and DPI fit logic is retained.
- Shell painting uses separated Capricorn and Cyberchip entry points
  under one consistent industrial silhouette with theme-only pigments.
  Horizontal and vertical accents follow the same structure (top/bottom rails
  become left/right rails), with theme-specific trace variations.
- New local setting `VerticalTextDirection` (bottom-to-top/top-to-bottom)
  is backward-compatible in dock-preferences.json. No changes to Python,
  voice pipeline, model loader, memory or tool permissions.
- Portable smoke test adds checks for distinct theme rails, traces,
  nameplate, buttons, metallic contacts; vertical dimensions and ordering;
  direction serialization/validation and older preference migration.

## Windows test
```powershell
git pull origin feature/s8-3-supertonic-local-backend
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```
Test Capricorn and Cyberchip in Horizontal Normal and Vertical Normal,
including names of different lengths. Rotate name in both directions. Check
that Cyberchip has no pink rail/nameplate and that the vertical version keeps
the same visual identity as horizontal. Repeat Compact/Collapsed, changing
scale 85/100/140/180, opacity and multi-monitor DPI, summon, right-click
Menu->Chat and left-click Menu->Settings, restart preference persistence.
Visual verification and a Windows compile are still pending.
