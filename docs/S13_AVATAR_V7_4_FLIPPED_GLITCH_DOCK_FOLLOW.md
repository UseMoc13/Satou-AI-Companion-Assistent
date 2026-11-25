# Avatar V7.4 — native flipped perch, idle-glitch alignment, dock attachment

Base: `feature/s13-avatar-v7-3-stable-window-follow-facing-minimize`
at `b745558c4679c9e56a2c554ee5322a18aa3d6793`.
New branch: `feature/s13-avatar-v7-4-native-flipped-idle-glitch-dock-follow`.

## Real Windows owner feedback from V7.3

- The desktop app built successfully and **487/487 compact smoke checks passed**.
- Window move/resize follow, immediate minimize-release, stationary new
  covering-window floating, perched blink direction and all V6 regressions
  passed on the owner's Windows desktop.
- Three issues remain: perch left/right should **actually use optional
  `*_flipped.png` assets**; `idle_blink_glitch.png` appears shifted
  upward relative to Modern idle; Capri must keep her seated position when
  the **Satou dock itself** is dragged around.

## Narrow correction

### Native flipped perch
V7.3 selected native `perch_flipped` etc., but then applied
`CanonicalFacingClip`, silently replacing the selected alternate clip
with its normal variant. V7.4 removes that late substitution.
`CapriPerchFacingPolicy.SelectRender` explicitly outputs both the
chosen native clip and its left-facing GDI mirror flag. It covers
`perch`, `perch_blink`, `perch_talk`, `perch_music`,
`perch_glitch` and `perch_blink_glitch`; the normal clip remains
the fallback when the native variant is unavailable. The imported
alternate sprite sheets were previously reviewed as requiring a
horizontal GDI mirror; V7.4 preserves that existing transform.

### Idle blink glitch pivot
The 116×384 Modern idle and `idle_blink_glitch` had different drawing
pivots: 21 source-pixel vertical difference and the idle Modern 11
source-pixel horizontal offset was missing from the glitch renderer.
`CompanionScenePolicy` now uses `StandingTop` and a shared shift for
the glitch and optional flipped glitch source. Perch, laydown,
generic 240px glitch, their frame scales and all probability
configurations are unchanged. Artist PNGs are not modified.

### Dock-local support
The old `TickNonWindowRest` follow passed Capri's **absolute screen
center** to `TrySeat` after every dock move. Thus the avatar could
slide toward another point or lose her perch as the dock moved.
V7.4 stores the seated center in **dock-local X coordinates**, and
updates the pose whenever the dock reports `Move` or `Resize`, as
well as in the normal physics tick. The Y anchor follows the dock's
actual ledge top. Brief invalid layout geometry falls back to observed
dock translation, without resetting pose or moving to `(0,0)`.
Moving the dock via Settings likewise respects an active perch.
While the dock is being dragged, incidental coverage caused by the
moving dock is not counted as a newly opened obstruction; the original
stationary new-obstruction → floating behavior remains active after the
brief motion-settling window. Dragging Capri herself still uses the
original V6 drag/dangle logic.

## Windows acceptance — not yet executed for V7.4

From the project root, preserve all untracked files and `.env.backup`.
Do **not** run `git clean` or stage the whole working tree.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-4-native-flipped-idle-glitch-dock-follow
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Select window-edge **Ujung kiri**, seat Capri on a restored
   File Explorer window. The actual native `perch_flipped.png` should
   be used when installed, along with `perch_blink_flipped.png` during
   blink. Test `perch_talk` and perch/glitch effects. Test **Ujung
   kanan** using the normal non-flipped clip. Repeat after window
   motion, resize and minimize.
2. With Modern idle and micro-glitch chance turned up, ensure
   `idle_blink_glitch.png` does not jump vertically or horizontally
   from the idle sprite's baseline. Check at different avatar scales
   and while floating. The native sprite frames themselves were not
   edited; visual test is required to verify pixel alignment.
3. Seat Capri on the dock through normal gravity contact. Drag the
   **dock grip** left/right/up/down, including a long drag, and verify
   Capri stays at the same dock-relative point, never snaps to idle or
   floats merely because the dock moved. Repeat dock resize/layout
   change through Settings. Drag Capri off the dock afterwards and
   check the original dangle behavior.
4. Repeat V7.3 accepted tests: application HWND movement and resize,
   immediate falling on minimize, obstruction → floating lock,
   always-on-top, folder-icon seating, shadow and all glitch chances.

## Test evidence / gate

Added pure C# smoke assertions for flipped clip choice, glitch Y/X
pivot invariants and stable dock-local seat geometry. **This assistant
has not executed a Windows .NET build, the desktop smoke suite or a
live GUI session for V7.4**, so do not mark these owner checks accepted
yet. No local PNGs, transcripts, API keys or workspace files are pushed.
