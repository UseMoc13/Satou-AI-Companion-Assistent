# Avatar V7.7 — Local form.png + disapires.png teleport / recall

**Based on:** owner-accepted Avatar V7.6
(`feature/s13-avatar-v7-6-inward-screen-facing`, `faf31e4`).
**Branch:** `feature/s13-avatar-v7-7-form-disapires-teleport-recall`.
**Status:** code committed; Windows build, desktop smoke and GUI visual QA pending.

## Confirmed user-owned assets — do not invent files

The user clarified that `assets/other/teleport/arrival.png` and
`assets/other/teleport/recall.png` DO NOT EXIST.
V7.7 never references, generates or requires them.

Only these existing optional files are used:

```text
workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/
  sprites/form.png
  other/disapires.png
  heart/                  # unused, preserved
  chair/                  # unused, preserved
```

The **literal artist filename is `disapires.png`**. Do not silently
correct it to `disappears.png`. Files stay on the user's Windows
machine; no large binary assets, screenshots, or private workspace
contents are checked into Git.

## Desired rendering order

**Dock summon/recall arrival (show):**
- Current V6/V7 dock transit/overlay remains the authoritative sequence
  (speed, style, controls and permission gates unchanged).
- While the avatar materializes, play `form.png` from final frame to
  first frame where source is animated; draw `disapires.png` as an
  optional additional energy/slash overlay.
- At transit completion, reveal the *normal native Capri sprite*.
  For up to 360ms, replay `form.png` (reverse playback) at lower
  opacity **BEHIND** the normal sprite, fading with the VFX.
- Hide/recall plays the same `form.png` frames **forward**, and
  `disapires.png` as the extra energy layer, then hides normally.
- A left recall that relocates to the dock runs RecallOut → RecallIn.
  Right-click quick recall remains hidden after RecallOut.

**Scene/random/manual teleport between positions:**
- Leave half: forward `form.png` + `disapires.png`.
- Arrival half: reverse `form.png` + `disapires.png`.
- The existing safe hidden destination relocation remains at the
  transition midpoint. The new visual composition does NOT invent
  a second motion system.
- After teleport: short, subtle reversed `form.png` residual behind
  normal idle or landed pose. Window/dock/taskbar anchor mechanics
  from V7.6 are left as-is.

**Sprite details:**
- Optional `CapriTeleportEffects` loader uses local PNG bytes only,
  rejects symlinks/reparse directories, validates PNG dimensions and
  file sizes, loads in memory and disposes on pack reload/app exit.
- Auto layout recognizes common horizontal 384px strips and vertical
  384px-cell strips. **Unknown layouts are kept as one complete image.**
  A full-size screenshot-like image is NOT assumed to be 4×3 just because
  its dimensions are divisible by four and three. Real 4×3 sheets can
  opt into an explicit grid override.
- Frames play forward/reverse only where a verified layout yields
  multiple frames; single-image `disapires.png` still fades as a
  useful extra overlay.
- Black-key legacy sheets are made transparent when the corner
  pixel is opaque pure black. Existing alpha is kept otherwise.
- A small deterministic, pink/green, bezier ribbon effect supplements
  the real sprite artwork. It uses no external images or sound.
- With absent/invalid optional artwork, V7.6's existing sprite/render,
  dock transition and motion logic take over (no crash/no dependency).
- Transit FX only runs when the owner's existing style/scope permits it.
  `off` and Static intentionally remain no-animation paths.

## Optional sheet layout calibration

The user's screenshot is a visual preview; only the actual PNG's
width/height can confirm its native frame grid. Auto layout is the
default. If the real file is a multi-frame strip but clips incorrectly,
use these *optional* process environment settings before launching:

```powershell
# Example: ONLY if sprites/form.png actually has 12 frames across 1 row
$env:SATOU_CAPRI_FORM_GRID = "12x1"

# Example: ONLY if other/disapires.png actually has 8 frames across 1 row
$env:SATOU_CAPRI_DISAPIRES_GRID = "8x1"

python main.py --voice --avatar --character capri
```

Accepted grid is `<columns>x<rows>`, with bounded dimensions and
exact divisibility; invalid grid falls back to Auto. Do **not** copy
these numbers blindly: they are examples, not claims about the owner's
files. Start without either override.

## Windows acceptance checklist

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-7-form-disapires-teleport-recall
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Confirm actual local paths are `assets/sprites/form.png` and
   `assets/other/disapires.png`. No `arrival.png` or `recall.png`
   needs to be created.
2. With Transit style enabled, summon via Satou dock: form materializes,
   disapires adds an energy layer, real Capri appears afterward with a
   brief reverse-form trail **behind**, not in front of, the body.
3. Trigger recall from idle and while seated/floating. Check first hide
   at current position then correct entrance or hidden quick recall;
   no old-position idle flash, no snap/reset of dock position.
4. Trigger explicit `Teleport ke tempat acak` and a surface-emote
   teleport: forward form → hidden relocation → reverse form →
   afterglow; destination perch/laydown and native direction correct.
5. Turn FX style OFF or use Static: original safe no-FX transitions
   remain. Verify absent / corrupted optional assets don't crash.
6. Test Modern and Classic, Eco and Balanced, dock dragged around both
   halves of a monitor, native blink/glitch/shadow and topmost window
   following. Make sure `heart` and `chair` remain unused.
7. If frames are sliced incorrectly, note the actual image pixel size
   (e.g. Explorer Properties → Details). Use overrides above only after
   determining the true grid.

**Testing note:** Code-level inspection and added synthetic smoke cases
are not equivalent to a Windows .NET build or owner visual acceptance.
No source files from the user's local image pack were uploaded to Git.
