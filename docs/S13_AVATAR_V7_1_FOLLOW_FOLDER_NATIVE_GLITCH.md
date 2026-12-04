# Avatar V7.1 — Window-follow stability, folder contact and native glitch probabilities

Based on owner-reviewed V7 (`feature/s13-avatar-v7-window-follow-facing-glitch`).
This branch is `feature/s13-avatar-v7-1-window-seat-glitch-assets`.
**Windows build, desktop smoke and owner visual QA still need to be run.**

## Corrective changes

- **Attached-window follow:** the original seat local-X coordinate stays attached
  to its HWND. The *already seated* window is no longer subjected to initial
  landing eligibility when it is moved or resized. The avatar uses current HWND
  top/left geometry; if seated geometry briefly cannot be calculated, it applies
  observed top-left delta instead of instantly returning to idle.
  Transient window-geometry failures use a 10-check / 1.2-second debounce;
  icon/dock thresholds remain unchanged. Moving into an actually covering
  application can still trigger V6 occlusion → topmost floating.
- **Folder desktop icon:** file, shortcut and folder icons all use the same
  Explorer `SysListView32` rectangle path. A fresh drag release now allows
  additional bounded vertical tolerance for the transparent standing form
  when a folder icon is near the top of the desktop. The tolerance returns
  to normal after the brief release window; fullscreen visibility filtering
  is preserved. File/folder icon calibration remains Settings → Capri Pose →
  `DUDUK · FILE / ICON DESKTOP`.
- **Explorer folder windows:** `CabinetWClass`, `ExploreWClass` and
  `ExplorerWClass` are recognized using public HWND class only, without
  querying process names, folder paths or file contents. Folder-window X/Y
  calibration remains separate. An initially maximized/fullscreen window
  is still ineligible as an ordinary landing ledge.
- **Window ends & facing:** V7's `Ujung kiri`/`Ujung kanan` seat modes,
  manual perch-facing choices, optional `*_flipped.png` strips and actual
  GDI horizontal mirror are preserved. Changing perch-facing in Settings
  now immediately updates a seated Capri. Changing calibration while
  attached uses the same window-local seat anchor, not the old generic
  relative locator.
- **Modern native micro-glitch:** replaced the wrong generic 240px
  `glitch.png` for idle with **`idle_blink_glitch.png`**, 8 frames ×
  116×384. Seated perch supports `perch_glitch.png` and
  `perch_blink_glitch.png`; laydown supports `laydown_glitch.png` and
  `laydown_blink_glitch.png`, with optional `*_flipped` variants.
  No glitch changes pose, support HWND, floating state or mouse interaction.
- **Independent probabilities:** Settings → Random Events →
  MICRO GLITCH now includes 0–100% sliders for:
  normal idle, floating idle, perch glitch, perch blink glitch,
  laydown glitch, and laydown blink glitch. The existing toggle,
  interval and **global micro-glitch chance** remain an outer gate.
  Blink-specific effects have priority if both per-effect rolls pass.
  The settings are validated, persisted and migrated from prior V7 JSON
  without discarding shadow or calibration settings.
- **Compact terminal:** default desktop smoke remains one PASS summary;
  `--verbose` opts into per-check output. Pure smoke assertions cover
  correct asset selection, fallback, percentage boundaries, V7 → V7.1
  preferences migration, local window attachment debounce and generic
  folder-icon release geometry.

## Source assets

The user-provided `sprites.zip` contains `sprites/idle_blink_glitch.png`
(928×384), `perch_blink_glitch.png` (1568×384),
`laydown_blink_glitch.png` (2976×250), and relevant flipped variants.
The code **does not commit or transmit any user asset files**.
For an existing local desktop installation ensure the sprite PNGs are present at:

`workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites/`

The ZIP uploaded in chat does not install files on Windows automatically.

## Short Windows test

From the repository root (retain all untracked workspace files):

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-1-window-seat-glitch-assets
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Smoke output is compact by default; use
`dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -- --verbose`
if a particular check fails.

### Owner acceptance checklist

- [ ] Capri stays seated at the same window-local location when a normal
      File Explorer window is dragged and resized, without snapping idle.
- [ ] Capri can land on a desktop folder icon and on a normal Explorer
      folder **window**. Test folder icon at top screen and multiple monitors.
- [ ] The `Ujung kiri`/`Ujung kanan` settings place Capri at the
      corresponding edge and follow when the window moves.
- [ ] Changing perch-facing left/right while already seated updates
      the native sprite and blink; alternate `_flipped` clips also
      receive the intended horizontal mirror.
- [ ] Idle micro-glitch uses **idle_blink_glitch**, not the generic
      `glitch` clip. Set interval to 6 s, global chance 100% and
      relevant effect chance 100% to observe directly.
- [ ] Perch and laydown glitch chances work independently (including
      blink variants), with no seat or floating lock changes.
- [ ] Random large emotes remain off; original V6 shadow behavior,
      gravity/landings, dangle drag, fullscreen icon filtering and
      always-on-top remain intact.

**Gate:** V7.1 code has not been compiled or rendered in Windows by
this assistant. Tests and human visual acceptance must precede merging.
