# S11-D3C12 — Occlusion & Dock Opacity

Base: S11-D3C11 window awareness.

## Resting avatar
- Capri keeps the supporting window HWND, relative horizontal anchor,
  calibrated offsets, facing and pose while other applications overlap.
- The bounded z-order walk checks only windows above the supporting window.
  Uses window bounds (DWM extended frame bounds when available), skips
  cloaked/minimized/hidden and same-process windows, and does not read
  application content or activate/reorder other apps.
- Subtract overlapping rectangles from the avatar's WinForms Region:
  partial overlap clips only the intersecting portion and its hit target;
  multiple occluders are combined. Fully covered or fullscreen/invalid
  support cases suppress the whole avatar. When overlap clears, restore
  the original region and pose at its tracked relative location.
- Pause resting pose lifetime and phase during occlusion. Explicit drag,
  recall, pose exit and support closure clear the clipping state. Always
  on Top preference stays unchanged. Existing fullscreen fallback stays.
- Window-level rectangular approximation: custom transparent/shaped
  windows and exclusive fullscreen require separate Windows verification.

## Dock grip
- Left drag is unchanged; right click the grip to toggle normal/reduced
  opacity. Defaults: normal 100%, reduced 40%. Settings > Dock: normal
  70–100%, reduced 20–100%, reduced cannot exceed normal effective opacity.
- Amount and active mode persist in dock preferences. Opacity-only
  changes do not relocate or resize dock or interrupt avatar movement.
  Grip right click still works when dock position is locked.

## Test on Windows
git fetch origin
git switch --track origin/feature/s11-d3c12-occlusion-dock-opacity
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar

Expected 386 smoke checks (7 added to 379). Build and visual verification
are pending. Test partial/full ordinary window coverage, two occluders,
z-order changes, closing/moving cover, movement/resizing of supporting
window, fullscreen, minimize/restore, recall and manual drag. Test dock
right grip normal/reduced, custom percentages, locked grip, orientation,
restart persistence and no avatar relocation. 
