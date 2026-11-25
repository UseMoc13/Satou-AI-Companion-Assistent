# Avatar V7.7.1 — Two sliced spritesheets, corrected layer order

**Base:** `feature/s13-avatar-v7-7-form-disapires-teleport-recall` commit `3dfdfb6` (V7.6 remains owner-accepted).

**Branch:** `feature/s13-avatar-v7-7-1-both-sheets-correct-layer-order`

## Owner's visual correction (25 November 2026)

Both `assets/sprites/form.png` and `assets/other/disapires.png` are
**spritesheets**, not standalone images. In V7.7, unknown sheet layouts
could be shown as one huge image, and `form.png` was placed behind Capri
during the residual animation. Both are incorrect.

Required paint order on every teleport/recall and after-teleport effect:

1. **Back:** `disapires.png` sliced frame-by-frame (and optional pink/green energy).
2. **Middle:** actual Capri character animation (idle, seat, blink, etc.).
3. **Front:** `form.png` sliced frame-by-frame, including the REVERSED,
   fading 360ms **afterglow**, remaining IN FRONT of Capri.

No `arrival.png` or `recall.png` files exist or are required.

## Actual verified artwork geometry

The supplied `disapires.png` preview was inspected as an actual PNG,
**1448 × 1086 RGBA**, with **4 columns × 3 rows** and **362 × 362 px**
per frame (12 total). This exact 4:3 square-tiled grid now auto-loads.

The owner has now uploaded the **actual `form.png` image** for a
follow-up visibility bug. Its dimensions are **2048 × 203 px**. The
original artist made **8 horizontal frames**, **256 × 203 px each**
(`8x1`). Unlike Capri's normal 384px-tall standing strips, this
teleport art has a 203px cell height; earlier auto-layout returned
`0x0`, so `form.png` was silently skipped. The loader now recognizes
the verified original dimensions explicitly with **no environment
override required**.

Both sheets still support optional explicit grid overrides for alternate
artist releases; other safe auto layouts remain available.

Unknown layouts **do not draw as one full-image sprite**: the optional
layer is skipped, leaving native Capri functional. The sprite diagnostic
text shows `teleport frames: form=N, disapires=M`; a zero indicates that
layer is not available or its frame layout is unrecognized.

## Optional override only if auto layout misses the real form.png

In PowerShell, from the repository folder, *before* starting Satou:

```powershell
# EXAMPLE ONLY — choose the real grid based on the PNG's cell boundaries:
$env:SATOU_CAPRI_FORM_GRID = "12x1"

# Normally unnecessary because the supplied disapires is recognized:
$env:SATOU_CAPRI_DISAPIRES_GRID = "4x3"

python main.py --voice --avatar --character capri
```

`12x1` is NOT a claim about the real `form.png`; do not apply it blindly.
If its layout is uncertain, report its pixel dimensions and number of
cells for an exact configuration. Invalid / `1x1` layouts are refused.

## Implementation details

- Pure `CapriTeleportFxPolicy` verifies bounded sheet layout. No
  special one-frame fallback for a claimed spritesheet.
- `CapriTeleportEffects` opens only local asset PNGs in memory,
  validates sizes/symlink parents, slices a frame by native grid and
  exposes safe counts. No remote requests and no binary art committed.
- New paired passes:
  `DrawTransitionBack / DrawTransitionFront` and
  `DrawAfterglowBack / DrawAfterglowFront`.
- `AvatarForm.OnPaint` draws **back**, then its complete existing
  native character path, then **front**. Optional sprite effects **never
  set `painted=true`**, so they cannot suppress the actual Capri sprite.
- Leave and recall-out play slices forward; arrival / recall-in play
  slices reversed. Afterglow uses reversed `form.png` at decreasing
  opacity, foreground only.
- Existing transit and scene teleport state machines, permissions,
  physics, dock-window anchors, native V7.6 animations, overlay
  cancellation, and topmost remain unchanged.

## Tests / Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-7-1-both-sheets-correct-layer-order

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

- [ ] Source diagnostics show **`disapires=12` and `form=8`** for
      the two actual uploaded PNGs, with no custom grid env needed.
      If `form=0`, check the exact file path, PNG dimensions, and that
      the runtime is loading the new branch.
- [ ] Dock summon / teleport-in: disapires frame behind Capri, form
      animation in **front**, no full-sheet rectangle.
- [ ] Recall-out: correctly stepped per-frame disapires behind and
      form in front; character still renders in the middle.
- [ ] After arrival: reversed `form.png` frames are visible in front
      of Capri for up to 360ms, fading smoothly.
- [ ] Move/avatar random teleport and perched arrival use the same
      layering without resetting seat anchors.
- [ ] No regression in Capri V7.6 idle shadow/glitch/facing, taskbar/
      dock lock, topmost, window minimize or motion physics.
- [ ] With missing/invalid asset, Capri still loads and no whole-sheet
      splash is shown.

Added **pixel-level synthetic image smoke checks** using a temporary
**2048×203 8-frame form** and **12-frame 4×3 disapires** sheet. They verify that the middle
blue test body is painted **over** disapires but **under** the form
overlay, with reverse animation and afterglow front. These automated
tests have **not** been run by the assistant (no Windows .NET SDK).
Owner confirmation is required before marking V7.7.1 accepted.
