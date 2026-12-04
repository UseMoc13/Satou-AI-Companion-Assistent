# S11-D2A0.3 — Dock vertical repair and compact layout

User feedback: the vertical dock produced an awkward narrow stack and did
not resemble the desired illustrated horizontal "Capricorn" dock. The
reference was user-supplied; the implementation uses original C# shapes,
not asset copies.

## Changes
- Dedicated `DockLayout.Calculate` geometry for Horizontal and Vertical
  rather than rotating the same control sequence. Normal vertical reserves
  a 154-unit wide header column for the model name; buttons are centered
  in independent, nonoverlapping hitboxes.
- Three display states: Normal (name, status and buttons); Compact (status,
  Menu, Summon, Minimize, no name); Collapsed (drag grip and Expand only).
  The last Normal/Compact selection is retained across Collapse/Expand.
  The previous `Collapsed` JSON field is preserved for backward compatibility.
- Settings > Desktop Dock > Tampilan dock selects Normal/Compact/Collapsed.
  Left-click the dock minus/plus for Collapse/Expand; right-click toggles
  Normal/Compact directly. Native button hit-testing, keyboard and menu
  right-click remain intact.
- Capricorn art improved to match the illustrated layout language: beveled
  metallic perimeter, bright pink upper rail, crimson lower rail, circuit
  traces, metallic contacts, darker name plate, six-dot drag grip and
  accented octagonal buttons. Cyberchip mirrors those shapes using cyan.
  Other four themes remain available.
- Geometry is separated from WinForms handles and has smoke tests for
  control bounds and overlap at both orientations, all three display modes,
  four scales and three monitor DPIs. All rendering remains in local C#.
- No changes to Python, TTS/STT, model switching, chat transport or tool
  permissions. No licensed image assets are added.

## Windows verification
```powershell
git pull origin feature/s8-3-supertonic-local-backend
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

Check Capricorn Horizontal Normal/Compact/Collapsed at 85/100/140/180%;
Vertical Normal/Compact/Collapsed (text, glyphs, no clipping);
collapse/expand remembers Compact, right-click collapse switches mode;
drag, lock, settings via left Menu and chat via right Menu, Summon;
theme variants, DPI/secondary monitor, F9 with avatar hidden, restart
preference persistence. This change has not been compiled on Windows by
the authoring environment. Do not delete local untracked files.
