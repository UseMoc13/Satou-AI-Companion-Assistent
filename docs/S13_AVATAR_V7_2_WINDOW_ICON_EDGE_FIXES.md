# Avatar V7.2 — HWND anchor + direct folder/window drops + edge facing

Branch: `feature/s13-avatar-v7-2-window-icon-edge-fixes`  
Base: `feature/s13-avatar-v7-1-window-seat-glitch-assets`, commit `fd56fff8`.

## Scope
Owner's latest V7.1 acceptance has **three still-open groups**: follow on
window move/resize, desktop folder icon / File Explorer window seating, and
left/right titlebar edges with corresponding perch sprite direction.
V7.1 idle_blink_glitch, all chance sliders, floating/perch/laydown glitches,
and V6 physics/shadow/dangle/topmost behavior are already accepted; this
increment deliberately does **not** edit glitch code, probability settings,
or the older V6 behavior.

## Changes
- A separately timed **33 ms geometry-only HWND follower** keeps a valid
  physics window perch aligned even in Eco animation mode. Existing
  scene/occlusion/animation work remains on its normal cadence. The
  anchor is relative to the supporting HWND, and right/left edge modes
  recompute from the live border on resize. The old (0,0) teleport on an
  invalid first anchor is blocked, while transient drag/resize failures
  preserve the prior position or apply measured window delta. The existing
  longer missing-HWND debounce remains untouched.
- **Mouse release** can now snap intentionally onto a desktop Explorer icon
  from bounded icon rectangles and visible-body or pointer contact, even
  when the standing character's feet did not cross the icon Y-position.
  Icon checks still reject icons behind covering windows. No icon name,
  file path, screenshot or content is read.
- The same deliberate release path can snap to an eligible regular app
  titlebar, including **File Explorer folder windows**. File Explorer
  window calibration remains independent from desktop icon calibration.
  Maximized/fullscreen windows are still ineligible as an initial ledge.
  If no support matches the drop, V6 gravity and floating selection apply.
- Selecting **Ujung kiri** now forces perch facing left; **Ujung kanan**
  forces facing right, for perch, blink, talk and glitch with the existing
  native GDI mirror / optional `*_flipped` assets. In Auto edge mode,
  the independent facing setting continues to work. Window inset or
  facing calibration no longer drags an explicit edge seat toward center.
- Desktop smoke now includes pure drop-contact geometry and edge-facing
  assertions. The new `CapriDropContactPolicy.cs` is included in its
  compile item list.

## Windows acceptance (not yet executed)
Run in a clean local working tree, retaining private avatar PNG assets:

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-2-window-icon-edge-fixes
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Test on an **ordinary non-maximized** File Explorer folder window:
1. Drag Capri onto the titlebar, release, then move the window in all
   four directions while Capri remains seated; repeat across a resize.
   Check that the avatar does not idle, warp to (0,0), or lag noticeably.
2. Select Settings → Capri Pose → window perch edge `Ujung kiri`. Seat
   Capri, move/resize and check that she stays at the left edge and faces
   **left**, including automatic blink. Repeat `Ujung kanan` facing
   **right**. Auto edge must preserve chosen manual facing.
3. Drag-release onto a **desktop folder icon** (including a top-row folder).
   Verify she sits on that specific icon, not on the taskbar or random
   window. Repeat on File Explorer titlebar. Desktop-folder icon and
   Explorer-folder window X/Y offsets are different settings.
4. Verify idle micro glitch uses `idle_blink_glitch.png`; perch,
   laydown and floating glitch chances remain independent and leave
   support/floating locks intact. Test topmost, shadow, dock/taskbar,
   dangle, gravity and all formerly accepted V6 behaviors.
5. Run desktop smoke in compact mode. If a test fails only then use
   `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -- --verbose`.

## Gate
Only a GitHub source patch plus synthetic assertions were authored here.
This environment has no .NET SDK or live Windows GUI; **no build, C#
smoke, live WinForms run, or owner visual acceptance has been performed**.
Do not merge until these checks have passed. Source-only inspection is
not equivalent to GUI acceptance.
