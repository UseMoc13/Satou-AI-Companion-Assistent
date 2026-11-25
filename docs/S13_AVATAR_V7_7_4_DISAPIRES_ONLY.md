# Avatar V7.7.4 — Teleport without foreground form

Branch: `feature/s13-avatar-v7-7-4-disapires-only-no-form`  
Base: V7.7.3 (commit `05fecd1b40d79c7352b73681f1c8d966f4526cb9`)

## Owner decision

The owner explicitly **canceled using `sprites/form.png`** in Capri
teleport/recall. This branch removes the earlier front layer entirely.
The file is **not deleted from the user's Windows workspace**; it is
simply never opened or used by the avatar's teleport feature.

## Actual V7.7.4 behavior

- Optional external sprite: **`assets/other/disapires.png` only**.
- The uploaded `disapires.png` is a **4 columns × 3 rows sheet** of
  **362 × 362 px** cells (12 total) when the original 1448×1086 asset is used.
- Paint order: disapires and existing pink/green energy **behind Capri**,
  then the normal idle, perch, blink or other character art, **with
  no foreground sprite or residual form animation**.
- Transit-out/recall uses forward frames; arrival uses reverse frames,
  with an optional **disapires-only residual behind Capri**.
- Existing dock summon/recall, scene teleport, overlay trail, actor
  position and physics, native shadow/glitch, taskbar and window
  attachment from V7.6 remain in their original code paths.
- The former form-specific topmost promotion is removed, returning the
  original ordering to the native cross-window teleport beams.

Removed completely from current C# runtime and smoke: form.png file
loading, 8×1 inference, environment variable
`SATOU_CAPRI_FORM_GRID`, form frame count diagnostics, 8-frame foreground
timing, transition front passes, afterglow front pass, form-specific
topmost handling, and synthetic tests for form.

`SATOU_CAPRI_DISAPIRES_GRID` remains optional, and sprite load errors
are still diagnosed specifically for that image. The optional PNGs are
never checked into the code branch, and the owner's untracked files,
`heart` and `chair` are untouched.

## Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-7-4-disapires-only-no-form

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Expected smoke diagnostic for the user's original disapires asset:

```text
[AVATAR FX] disapires.png: found, frames=12
[AVATAR FX] load details: disapires.png: 1448x1086 grid=4x3 frames=12 OK
```

- [ ] All desktop smoke checks pass without asking for form.png
- [ ] During summon / recall, disapires is animated **behind** the character
- [ ] Foreground contains no form.png or second sprite overlay
- [ ] After-teleport residual (if present) is **behind** the character only
- [ ] Window/taskbar/dock seat, dragging, glitch, shadows, native facing
      and voice remain stable

Assistant does not have a Windows .NET SDK, so new branch code was
reviewed but desktop build and GUI test are **owner-side pending**.
