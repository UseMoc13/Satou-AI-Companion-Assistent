# Avatar V7.7.2 — form.png foreground visibility regression fix

**Base:** `feature/s13-avatar-v7-7-1-both-sheets-correct-layer-order`
commit `479dcb7`. **Branch:** `feature/s13-avatar-v7-7-2-foreground-form-visibility`.

## Observed owner bug

The owner updated to V7.7.1, successfully compiled
`Satou.Desktop` and passed **498 smoke checks, zero failures**, but
`form.png` still did not appear in front of Capri during teleport.

The local asset is not missing from the conversation. We inspected the
**actual** `form.png` supplied by the owner, 2048×203 RGBA (8×1),
and `disapires.png`, 1448×1086 RGBA (4×3).

### Actual source alpha coverage

The fractions below are **nontransparent source pixels in each form
frame**, calculated from the owner's real PNG (256×203 per frame), not
a synthetic full-opacity test asset:

| Form frame | Nontransparent fraction |
|---|---:|
| 0 | 26.61% |
| 1 | 30.23% |
| 2 | 19.47% |
| 3 | 12.21% |
| 4 | 7.00% |
| 5 | 2.75% |
| 6 | 0.59% |
| 7 | 0.34% |

V7.7.1 performed `7→0` for arrival, then immediately started a
second `7→0` afterglow while fading alpha from 0.72 toward zero.
Nearly invisible frames 6–7 occupied the beginning of both phases,
and later visible frames coincided with a heavily faded foreground.

A second issue: dock/scene electric/glitch beams use a **separate
topmost `DockTransitOverlay` window**, shown after `AvatarForm`.
Even correctly ordered GDI painting **inside** the avatar form could
be covered by this separate window during transit. Normal topmost
refresh is disabled while `transit.Active` or scene teleporting.

## Implemented fixes

1. `CapriTeleportFxPolicy.FormFrontFrame` adapts only the verified
   original 8-frame form sheet:
   - Recall/departure: full `0→7` dissolving frames, unchanged.
   - Teleport arrival: `5→0` so colorful frames are reached earlier.
   - Afterglow: `3→0` reverse replay, avoiding empty leading frames.
   - Other sheet frame counts retain their original policies.
2. Afterglow duration now 480ms (formerly 360ms). Opacity remains
   strong through 78% of the period, then smoothly fades to zero
   during the last 22%. It remains a normal `form.png` source sprite
   **IN FRONT** of Capri, with native `disapires.png` **BEHIND**.
3. After a dock or scene beam `DockTransitOverlay.Show()`, locally
   promote the already-visible avatar form to top of the Windows
   topmost band via `SetWindowPos(...SWP_NOACTIVATE)` when a native
   form sheet is available. This keeps the beam visible *outside*
   the avatar form, while the foreground form sprite is no longer
   obscured by the beam window. The ordinary `EnsureTopmost` behavior
   for window following, drag, menus and other visual packs remains
   unchanged; this is a specific short-lived transit ordering fix.
4. Smoke tests now use the **2048×203 8×1** synthetic form layout,
   verify visible-frame selection and afterglow alpha, source clipping,
   and the `disapires → native Capri → form` paint order.
5. Smoke also probes the **real local PNGs on disk** from the project
   working directory (when present), prints their actual detected
   frame counts and the saved `summon/recall/hide` transition styles.
   It errors when both local files exist but cannot be loaded as
   animated sheets. This closes the gap where synthetic fixtures
   passed while the user's actual sprites were unrecognized.

Neither binary PNG is copied into Git; `heart` and `chair` folders
remain untouched. Voice, tool permissions, Groq/Ollama routing, and
memory components are not modified.

## Windows test

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-7-2-foreground-form-visibility

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Smoke should print something equivalent to:

```text
[AVATAR FX] local form.png: found, frames=8; other/disapires.png: found, frames=12
[AVATAR FX] transit styles: summon=electric, recall=electric, hide=electric
```

Values of the style names depend on the user's own saved preferences.
If the file is missing or `frames=0`, inspect the path/layout. If a
style is `off`, the owner's existing settings deliberately disable
that transition FX: choose a non-off style in Settings. No new
`arrival.png` or `recall.png` file is needed.

Acceptance:
- [ ] Actual local PNGs report form=8 and disapires=12, not only fake
      synthetic fixtures.
- [ ] Dock summon and recall show a pink/green `form.png` foreground
      above the body, not hidden under the separate native beam.
- [ ] Scene teleport shows `form.png` arrival as visible frames 5→0.
- [ ] The following 480ms foreground afterglow replays frames 3→0
      clearly before its final dissolve.
- [ ] Disapires stays behind character; no misplaced full sprite-sheet.
- [ ] No change to docking, windows, taskbar, gravity, glitch shadow,
      native perch/blink, multi-monitor facing or voice.

**Build and GUI runtime not yet tested by assistant (no Windows .NET
runtime). Owner-side acceptance remains required.**
