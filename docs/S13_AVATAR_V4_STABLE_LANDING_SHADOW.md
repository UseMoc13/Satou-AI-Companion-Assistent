# Avatar V4 — Stable Seating, Swept Collisions, Verifiable Shadow

**Base:** `feature/s13-avatar-v3-shadow-controls-drag-reset`

**Status:** Committed prototype; smoke build hotfix committed after owner-reported CS1069. Windows smoke and live visual checks **pending**. V3 owner baseline: build success, 456 smoke checks passed, 2,898 Python tests passed (3 skipped), but **real avatar behavior failed acceptance**. Do not count V3 tests as proof this V4 fix works.

## Why V3 looked broken

1. Physics used the center pixel of the large transparent WinForms avatar for ledge detection. Narrow desktop icons and edges of dock/window could be crossed visually without that exact point hitting a surface.
2. Window selection had two stages: it selected the nearest window **before** confirming the native `perch` placement could actually fit. If placement then failed, the rest of the windows were ignored, so Capri fell past them.
3. The existing rest-occlusion watcher could immediately abandon a newly landed perch when an already-open application overlapped the avatar. Explorer/dock bounds may also be temporarily stale. The resulting `StopScene(false)` + floating state looked like one frame of sitting followed by regular idle.
4. V3 shadow outline was only ~4–7 pixels outside the opaque Modern body. Most of the adjustable color/alpha was hidden behind the sprite, making Settings appear ineffective. Tests previously validated the settings JSON, not GDI rendered pixel results.

These are code-path findings; precise Windows reproduction still needs the owner.

## Implemented in V4

- Swept collision against the **visible torso width** with ±12px baseline tolerance, not only an X center point. Native drag `dangle` remains unchanged.
- Window enumeration checks `TryDropPlacement` for every eligible candidate before choosing its ledge. Dock, taskbar and Explorer desktop icons also use widened sweep geometry.
- Physics perches are explicitly marked persistent with no emote timer; on landing the existing overlapping foreground is recorded as baseline rather than treated as a new obstruction.
- Missing window, icon or dock bounds require three consecutive missing checks after 650ms seating grace before forcing a state change. New overlap or changed foreground afterward can still switch seated Capri to always-on-top floating.
- Shadow layer offsets widened to 12px+ for visibility. Tint/opacity now share a single `CapriShadowStyle.TintMatrix` method between renderer and **real GDI bitmap pixel tests**, which check that changing tint changes RGB and changing opacity changes alpha. Existing Windows Color Picker, opacity, layer count and persistence are preserved.
- Compact one-line terminal smoke is still default. Use `--verbose` only to inspect individual checks.
- No new sprite assets/audio, no shell file names or contents, and no changes to Groq/Qwen, TTS, memory, or tool permissions.

## V4 smoke build hotfix (2026-11-25)

The owner confirmed the **main Windows desktop project builds successfully** and the
Python full suite passes (`2,898` tests, `3` skipped), but the V4 smoke project
failed at compile time:

```text
CapriShadowStyle.cs(48,44): error CS1069: ColorMatrix requires System.Drawing.Common
```

Cause: the standalone smoke project was targeting `net10.0` and did not
reference the Windows Desktop framework containing GDI+/WinForms types.
The smoke project now targets `net10.0-windows`, enables
`UseWindowsForms=true` and `EnableWindowsTargeting=true`. It remains
a **console** smoke executable and does not open a GUI. The visible-body
collision regression also now permits an 8px overlap at a narrow icon
edge, matching its synthetic test case. Both are committed on this
**same branch** and require a fresh Windows `git pull` and rerun.
Do not claim the smoke suite passed based on the earlier failed run.

---

## Windows test

From the project root (do **not** delete untracked workspace files):

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v4-landing-shadow-diagnostics
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

### Short visual checklist

- Capri Modern: drag above a normal window; release; `perch` should last and follow the window, not flash to idle.
- Repeat for Satou dock, taskbar, and visible Explorer desktop file/icon. Release slightly left or right of their centers to test swept body collision.
- Open/move a new overlapping foreground window after Capri has been seated for >1s: Capri should become persistent floating with always-on-top. Existing overlaps before landing should not immediately reset the pose.
- Settings → Capri → Shadow: test `#FF0088` vs `#00FF88`, opacity 0/8/30%, 1 vs 4 layers. Visual tint and strength should change instantly; restart should retain values.
- Verify original drag `dangle`, chance/streak floating, non-floating drop, and compact smoke output. Test 100%/150% DPI and a second monitor if available.

`PASS: [AVATAR SMOKE] checks=N | failures=0 | detail=hidden (--verbose)` prints actual N after tests pass. A failed pixel test must now stop the smoke suite with a specific `FAIL:` message.

**Merge gate:** Windows .NET build + smoke, full Python suite, and actual user visual acceptance. Do not merge V4 to main solely because static source checks pass.
