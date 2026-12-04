# Avatar V3 — Permanent Adjustable Shadow and Drag-to-Fall

Base: `feature/s13-avatar-v2-grounded-float-lock-surfaces`

Status: implementation committed; Windows .NET build, smoke suite, and manual visual acceptance **pending**. Owner's V2 baseline (not V3): desktop build succeeded, 450 smoke checks passed, Python full 2,898 tests (3 skipped).

## Behavior changes

- Floating is **stable indefinitely while Capri is left alone**. There is no timeout.
- **Actually dragging** Capri cancels that floating lock. On the new release, a high-screen release can activate floating again after three qualifying high drops within 15 seconds or with the existing 12% chance; otherwise Capri falls, and gravity can seat her on a window, dock, desktop icon, taskbar, or screen floor. A stationary click does not cancel floating. Lost drag capture falls safely.
- The native `dangle.png` selection and facing during mouse-held drag are unchanged.
- Shadows are **continuous**, not enabled/disabled by a timer. They follow Capri's bob via delayed shadow offsets.
- Shadows use the **matching source sprite** in Modern standing, walking, dangle, perch/laydown and other active native poses. No Classic standing texture is substituted for Modern idle.
- The effect is now a colored silhouette rather than black. First-pass default is dark muted purple (`#30283F`), **8% opacity**, **2 layers**; following layers fade further. For contrast with V2, the previous approximately 10–23%-opacity black silhouettes are removed.
- `Settings → Capri → CAPRI MODERN · SHADOW / AFTERIMAGE` exposes the Windows color picker (persisted #RRGGBB), opacity (0–35%, zero hides), layer count (1–4), and **Reset bayangan**. Changes apply immediately; local values are validated and saved in `workspace/avatar/behavior-preferences.json`.
- Random ambient pose/event schedule remains OFF, and the manual pose list is paused except asset calibration preview. This update does not touch voice/model routing, tools or memory.

## Windows test — compact terminal

Run these commands **from the project root**. Existing untracked workspace files should be preserved; do not use `git clean`.

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v3-shadow-controls-drag-reset
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

By default the desktop smoke suite outputs only **one PASS summary line** with its actual check count (no hundreds of `OK` lines). Extra checks verify the new drag-to-fall behavior, chance-based reacquisition, custom color/opacity/layers persistence, boundary validation and per-layer opacity tapering. To see every check, append `-- --verbose` to the smoke test command.

### Visual acceptance

1. On Capri Modern, verify a shadow is always present behind every normal visible sprite, with lighter default opacity and no random disappearance. Check idle, floating, falling, sitting, walking and held-drag `dangle`. During teleport transitions the silhouette may intentionally disappear alongside the body.
2. In Settings → Capri, change color, opacity and layers while watching Capri; confirm immediate live updates and persistence after restart. Try opacity 0 and 1/4 layers.
3. After floating is active, **leave Capri untouched**: she must not fall. **Drag her** to any position and release: she should fall and perch (unless high-screen chance/streak reselects floating). A simple click without displacement should keep floating.
4. Drag repeatedly to the upper half three times within 15 seconds: floating reacquires; alternatively trigger by chance on individual qualifying drops.
5. Confirm taskbar, application, dock and Explorer desktop icon collisions continue working; no regressions to active `dangle`, memory/voice, multi-monitor, 100%/150% DPI, or allowed Settings.

No screenshots, new artwork, generated audio, cloud calls, or user file contents are saved or transmitted by this update.
