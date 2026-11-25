# Avatar V7.7.3 — Investigating local form.png frames=0

**Base:** V7.7.2 commit `3c7904fae0ffe7e10e0807b95f42b40c3639ea40`.  
**Branch:** `feature/s13-avatar-v7-7-3-form-loader-diagnostics`.

## Verified bug report

Owner used **Windows 11** on the active V7.7.2 branch. The desktop
compiled successfully, but the smoke failed after reporting:

```text
[AVATAR FX] local form.png: found, frames=0; other/disapires.png: found, frames=12
[AVATAR FX] transit styles: summon=capri-glitch, recall=capri-glitch, hide=capri-glitch
FAIL: real local Capri teleport PNGs load as sliced sprite sheets
```

The source `form(2).png` supplied in this chat **was inspected as a
valid 2048×203 RGBA PNG**, composed of eight horizontal cells of
256×203. The file contains real, mostly transparent artwork; source
frame counts are not the issue *for the uploaded file*. Likewise, the
existing `disapires.png` layout is 4×3 (12 frames).

However, the smoke report only tells us that the file **at the local
Windows path** was found, not that it has the same PNG dimensions as the
uploaded version, is on a normal local directory, or decodes in GDI+.
V7.7.2 returned `null` silently for every failure, concealing the
true cause. Until detailed Windows diagnostics run, it is **not
established** which local precondition caused the 0 frame count.

## Changes

1. Keep the exact original `2048×203 → 8×1` layout. Add a bounded
   **form-specific 8×1 inference** for rescaled copies (e.g.
   `2048×204`, `4096×406`) whose per-frame aspect ratio remains
   close to the original. This fallback is only for `form.png`; it
   does not change the `disapires.png` 4×3 grid detection.
2. Introduce the diagnostic `CapriTeleportEffects.TryOpen(root, out fx,
   out details)` overload. The original two-argument overload stays
   backward compatible. Each local sprite independently reports:
   - file missing or linked/reparse path,
   - file length out of range, PNG signature, actual pixel dimensions,
   - frame grid/invalid override,
   - GDI+ decode failure with exception type,
   - success as `2048x203 grid=8x1 frames=8 OK`.
3. `AvatarForm` appends the diagnostic to its existing sprite status
   when `form.png` is unavailable, instead of reporting a successful
   `disapires` load as though both effects were working.
4. Desktop smoke prints **`[AVATAR FX] load details:`** on every run
   in addition to `found / frames` and configured effect styles,
   before reporting any failure.
5. Add deterministic smoke checks for rescaled eight-cell form strips
   and correctly reported malformed local PNGs.

**Layers are unchanged:** disapires **behind Capri**, native Capri in
the middle, form **in front** during teleport and 480ms post-teleport.
No additional PNG file, external network access, tool permission,
voice/memory change, or modification to local user assets.

## Windows owner acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-7-3-form-loader-diagnostics

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

**First inspect these three exact lines:**

```text
[AVATAR FX] local form.png: found, frames=8; other/disapires.png: found, frames=12
[AVATAR FX] load details: form.png: 2048x203 grid=8x1 frames=8 OK | disapires.png: ... frames=12 OK
[AVATAR FX] transit styles: summon=capri-glitch, recall=capri-glitch, hide=capri-glitch
```

Actual local PNG dimensions and style values may differ. If `form=0`,
the **load details** line now reveals which check failed. If the
diagnostic says `unknown frame grid`, inspect the local `form.png`
file dimensions and, if its actual native sheet has 8 columns and one
row, test with `$env:SATOU_CAPRI_FORM_GRID = "8x1"`. If it says
`load failure: ...`, investigate local file integrity/decoder rather
than repeatedly changing animation opacity. If it says linked/reparse,
check that the file and sprites folder are locally available and not
redirected through an untrusted link. Do not delete unrelated local
untracked files, `heart`, `chair`, or user settings.

Then confirm visual acceptance:
- [ ] `form=8`, `disapires=12` and valid load details.
- [ ] foreground `form` is visible during summon/recall.
- [ ] reversed `form` remains in front for 480ms after teleport.
- [ ] `disapires` remains behind native Capri animation.
- [ ] dock/window/taskbar attachment, physics, native glitch/shadow
      from owner-accepted V7.6 stay unchanged.

**No .NET SDK or WinForms runtime is available to this assistant**;
branch tests have been authored and source inspected but **not executed
on Windows**. The owner's V7.7.2 smoke failure does not imply success
on this new branch.
