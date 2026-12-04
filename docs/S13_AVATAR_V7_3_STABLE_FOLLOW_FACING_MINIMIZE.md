# Avatar V7.3 — Stable window attachment, native facing, immediate minimize

Branch: `feature/s13-avatar-v7-3-stable-window-follow-facing-minimize`  
Base: V7.2 `25704581`.

## Owner-reported failures (V7.2 Windows visual test)

- Capri seats successfully, but seated sprite does not visibly turn left/right.
- Moving a window makes the seated avatar transition back to standing idle;
  desired behavior is continuous seating on the **same HWND**, at the same
  local horizontal anchor (left/right border mode must survive resize).
- Minimizing a supporting app window leaves Capri seated for about a second;
  desired behavior is to detach and begin gravity almost immediately.

## Corrections

1. **Real window motion vs. a new obstruction:** store the last measured
   HWND position/size change and keep perched state during motion plus a
   650ms settling window. If the support itself is foreground, do not treat
   z-order changes from activating that same app as a new covering window.
   The existing stationary *new* covering-window behavior still transitions
   to floating, and a genuine missing HWND still uses its debounce.
   Normal follow remains the dedicated 33ms geometry-only WinForms timer.
2. **Explicit minimize:** call `IsIconic` for the attached HWND before
   the normal missing-window geometry branch (also in the dedicated timer).
   Minimize releases the seat and begins existing gravity on the next
   visible timer tick. Do not use the 10-check / 1.2s transient-geometry
   debounce for a positively minimized window.
3. **Real left/right facing:** in Edge=Auto and Facing=Auto, orientation
   follows the actual seated body's left/right half of the supporting
   window. Edge=Left or Right has priority; explicit facing applies when
   edge is Auto. Reevaluate on seating, settings updates and window resize.
   Render canonical `perch`, `perch_blink`, `perch_talk`, `perch_music`
   and perch-glitch strips (when available), applying only one renderer
   mirror when left-facing. This avoids a `*_flipped` file with already
   mirrored pixels being mirrored a second time. The fallback still
   honors an alternate asset when the canonical strip is absent.
4. **Held drag-to-seat:** mark a successful held-rest perch as a persistent
   physics seat too, rather than having its missing-window handling lose
   debounce and its pose expire on an ordinary scene timer.
5. Existing **glitch probabilities, selection timing, layout, shadow, dock,
   taskbar, drag dangle and cloud/local model routing are unchanged**.
   Only the visual source normalisation for seated perch glitches is
   affected; glitch overlay never modifies the support state.

## Windows test steps (must execute before accepting)

From repository root, with current local changes first checked/preserved:

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-3-stable-window-follow-facing-minimize
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

- Choose **normal (non-maximized)** File Explorer window. Drag Capri onto
  the titlebar, release and move it in four directions. Verify the avatar
  stays seated throughout, does not switch to idle/floating, and tracks the
  same location relative to the HWND.
- Resize the window repeatedly. In `Ujung kiri` and `Ujung kanan`, ensure
  Capri stays on the selected border, visually looks **left/right** and the
  `perch_blink` animation has the same facing. In Auto edge and Auto facing,
  drop Capri on the left half then the right half and verify left/right
  orientation; explicit facing must continue to override Auto facing.
- Minimize the **same** supporting window while seated. Capri should start
  falling promptly (on next 33ms timer tick); she should **not** stay
  seated for ~1 second. Restore or close the window and verify no stale
  attachment. Repeat minimizing from taskbar.
- While seated and stationary, bring another application to visibly cover
  the sprite; previous V6 transition to locked floating should still work.
  Moving the supporting window itself must not trigger that transition.
- Repeat held-rest contact and direct drop; test desktop folder icon,
  taskbar, dock and existing drag dangle. Check glitch idle is
  `idle_blink_glitch.png` and glitch settings are unchanged.

Only source edits and synthetic C# smoke assertions have been added here.
This assistant cannot execute Windows WinForms or .NET in its runtime.
**Build, C# smoke and visual acceptance remain UNVERIFIED.**
