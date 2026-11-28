# Satou/Capri C16 G24.3 — Camera Preview: size, position, visibility and TopMost

Date: 2026-11-28
Branch: `feature/c16-g24-3-camera-preview-layout-visibility`
Base: `feature/c16-g24-2-configurable-keyboard-slots`
Status: **code and tests committed; Windows build, runtime acceptance and physical stutter A/B PENDING**.
No change to G24.2 Keyboard Slot 1–5, mouse/scroll mapping, F12 stop, voice, camera capture engine, inference or gesture consent.

## Owner request and actual behavior

User confirmed G24.2 keyboard slots work. Requested four preview sizes,
optional visibility, initial corner, Always on Top without covering Capri avatar,
and a Hide-vs-Off experiment for pointer stutter when the preview is obscured.

**IMPORTANT:** G19.4 "PreviewEnabled=false" already meant NO HighGUI
drawing/window, while the *actual camera/MediaPipe and gesture recognition
continued*. It did not turn off the camera. Hiding preview is a *new
comparison option*, not a guaranteed performance fix.

New UI at Capri Settings > Gesture Control:

- Camera Preview mode: **ON / HIDE / OFF**
  - **ON**: OpenCV HighGUI displayed and repainted at existing <=14fps.
    Closing its X still follows the existing G23 safety handling.
  - **HIDE**: create the owned HighGUI window exactly once, call
    Win32 SW_HIDE, then skip `imshow`/overlay rendering and `waitKey`
    for the hidden window. Camera/inference/keyboard/mouse continue as
    authorized. If native hiding fails, destroy the preview window and
    fall back to no-render rather than risk an exposed window or repeated
    create/destroy loops.
  - **OFF**: NEVER create a HighGUI window; no preview drawing/event pump.
    Camera/inference/keyboard/mouse continue as authorized.
- Preview dimensions (display only, no change to camera resolution):
  - Sangat kecil: **240×180**
  - Kecil: **320×240**
  - Sedang: **480×360** (default)
  - Besar: **640×480**
- Initial preview position: **kiri atas / kanan atas / kiri bawah /
  kanan bawah**; default kanan atas. Clamped to the primary monitor
  work area. Win32 multi-monitor DPI scaling may differ, so native
  placement remains an owner acceptance item.
- Preview Always on Top: **OFF by default**. Operates only on the
  fixed-title HighGUI preview HWND and never edits Capri avatar windows.
  A native read-only EnumWindows scan checks visible top-level HWND
  rectangles owned by the known Capri desktop parent PID. An overlapping
  corner is skipped. If parent PID/rects cannot be inspected, or every
  corner overlaps Capri, preview is **NOT promoted to TopMost**. Native
  guard updates are rate-limited to 1 per 1500ms and only call
  SetWindowPos when placement or mode changes. The avatar HWND is never
  moved, elevated or modified.
- For a live moved avatar/window, collision detection periodically
  relocates/demotes the **preview only**. This is **best effort**, not
  a pixel-perfect no-overlap guarantee for all Windows compositor /
  layered avatar / DPI / monitor configurations.
- All settings are stored locally in the existing Capri G15 JSON.
  The new properties are init-only, preserving old positional args and
  fields. Legacy `PreviewEnabled=false` persists as `OFF`,
  **never silently upgrades to HIDE**. Unrecognized mode/size/corner
  invalidates settings and falls back through the old safe loader.
- A full G20.2 manually approved next session receives the extra
  four display arguments after the pre-existing 21 positional values,
  and before the optional G19 mapping snapshot. This grammar preserves
  older G15/G20 flags and the full G24.2 five keyboard slots; strings
  are exact allowlists and never shell commands.
- The fixed Capri parent PID is passed by Capri itself in an environment
  value exclusively to find other Capri windows for collision avoidance;
  it is not logged or interpreted as Windows input permission.
- Settings save NEVER opens the camera or changes an active session.
  Size/position/visibility/topmost changes apply on **next Stop/Start**.
  All audio/microphone and gesture consent remain independent.

## Why HIDE may or may not reduce cursor stutter

Old camera runtime already decouples camera capture with a
`LatestFrameCapture` thread and throttles visible overlay painting.
If a window is covered by a different app, a visible HighGUI renderer
may still perform `imshow`, overlays and `waitKey`, which may add UI
or compositor overhead. In HIDE, those display operations are skipped.
This *could* help when UI painting/window-compositor scheduling causes
interference, but it is only a hypothesis.

**OFF already avoids more display work than HIDE** (OFF doesn't even
create the preview window). Therefore do **not** assume that HIDE will
be smoother than OFF; HIDE could tie or be slightly worse.

Neither HIDE nor OFF disables camera reads, MediaPipe inference, the
gesture owner loop, cursor smoothing, or Windows input restrictions.
If cursor stutter remains equally bad in ON/HIDE/OFF, inspect the
read/inference time, fresh-frame drop count, native pointer readback,
foreground handoff and CPU scheduling rather than guessing the preview
was the cause.

G24.3 extends the existing bounded 10-second performance status:
- `[C16-G194] perf ... mode=shown`: visible preview
- `[C16-G194] perf ... mode=minimized`: minimized, paint skipped
- `[C16-G194] perf ... mode=hidden`: native HIDE
- `[C16-G194] perf ... mode=off`: no preview window

Each emits bounded FPS, `infer_ms`, `preview_ms`,
`read_ms`/`read_peak_ms`, and `drops` when available. No
camera frame, OS coordinates, app titles or private content is logged.

## Windows QA

From repository root, if currently on G24.2:

```powershell
git fetch origin
git switch --track origin/feature/c16-g24-3-camera-preview-layout-visibility
powershell -ExecutionPolicy Bypass -File .\scripts\g24_3_windows_acceptance.ps1
```

Expected, **NOT YET verified on the owner's Windows PC**:
- New `test_c16_g243_preview_window.py` **41/41** (fake OpenCV/Win32)
- G24.2 Keyboard Slot **36/36** preserved
- Full G9 offline regression **1363/1363**
- Voice bridge **9/9**
- `.NET Satou.Desktop` build: PASS (old CS0649 warning permitted)
- Avatar desktop smoke **930/930** (+10 C# preview settings assertions)
- No camera, mouse, keyboard or HWND mutation launched by automated QA.

## Manual physical acceptance

1. F12/Stop an active Gesture Control. Run `.\Start-Capri-Full.cmd` in
   ordinary (not elevated) PowerShell. Do not change the avatar pack.
2. Settings > Gesture Control: choose **ON**, **Sangat kecil**,
   **Kanan atas**, **TopMost OFF**; click **Simpan preferensi**.
   Start a *new* G20.2 session using the local consent popup.
   Confirm actual window dimensions/placement and that camera, mouse,
   scroll, and all G24.2 Keyboard Slot settings still work.
3. Stop F12. Repeat with **Kecil**, **Sedang**, then **Besar**, and
   each of the four corner positions. They must stay within the main
   display work area (respecting Windows DPI).
4. For **Always on Top ON**, keep the Capri avatar visible. Start ON
   preview and move Capri into/near the configured corner. Confirm
   preview chooses a nonoverlapping corner or loses TopMost, while
   avatar itself remains unchanged and clickable. If the preview can
   still obstruct Capri, report the geometry observation; do NOT add
   automated window-hijack or force-avatar moves.
5. Stop. Choose **HIDE**, leave other controls unchanged, save and
   approve the next session. The camera/gesture must still run and
   no visible preview window should remain. Check Capri status and
   the 10-second `mode=hidden` performance line.
6. Stop. Choose **OFF**, save and approve the next session; again
   no preview window, gesture still running. Check `mode=off`.
7. For each ON/HIDE/OFF condition, perform **the same 20–30 second
   slow cursor movement** (ideally a blank Notepad/Firefox window,
   not Discord), with the same room light and gesture calibration.
   Note subjective smoothness, FPS, `infer_ms`, `preview_ms`,
   `read_ms`, `read_peak_ms`, and frame `drops`.
   Repeat ON while another normal window obscures the preview.
   A repeated equal-condition comparison is more reliable than
   comparing one quick gesture.
8. Confirm F12 and Stop still terminate camera and release input,
   regardless of display mode. Do NOT expect closing the preview X
   to be the same as an explicit F12/Stop.

## Scope/limitations

- No new AI/mic/cloud permissions. No clipboard/window content access.
- No screen search, camera sharing or video recording.
- No global OS pointer input workaround and no privilege elevation.
- No attempt to override the avatar's TopMost or reposition Capri itself.
- No in-session show/hide toggle in G24.3: modify Settings, then
  stop/start with the existing consent popup. Live toggle can be
  a *separate* follow-up after the window lifecycle is validated.
- The preview window is still OpenCV HighGUI; changing its size is not
  changing the camera feed resolution or frame inference throughput.
- For fullscreen apps that prevent SetCursorPos, hide mode does not
  solve UIPI/input-desktop/RawInput limitations.

## Source references

- OpenCV HighGUI WINDOW_NORMAL / resizeWindow / moveWindow /
  WND_PROP_TOPMOST: https://docs.opencv.org/4.x/d7/dfc/group__highgui.html
- Microsoft SetWindowPos and topmost rules:
  https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-setwindowpos
