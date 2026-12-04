# Avatar V1 — Capri Modern gravity, idle hover, sprite shadow mapping

**Branch:** `feature/s13-avatar-v1-capri-modern-physics-aura` (from H39-C3c1).
**Scope:** Windows WinForms visual only; no change to Python model, Groq/Qwen, voice, memory, tool permissions, network, or personal assets. Windows build and visual owner acceptance **pending**.

## Owner requirements and implemented behavior

- **Capri Desktop Modern:** already the default `BehaviorPreferences.CapriDesktopPose="modern"`; do not override an explicitly saved Classic preference. Satou and CapriCore are unaffected.
- **Drag stays as-is:** existing `dangle.png` and scene-perch drag logic, facing, capture and offset remain authoritative **while holding the mouse**. Gravity starts only after release/capture loss, when no supported seated pose remains.
- **Gravity:** a bounded vertical fall with acceleration and maximum terminal speed. The landing plane is the current monitor work area bottom (top of taskbar where present). On a visible eligible application titlebar that the falling feet cross, Capri switches to the existing `perch` pose and follows the window. If that support window disappears, Capri resumes falling rather than teleporting to dock home.
- **Idle hover:** when released in the upper half of a monitor, the third qualifying release within 15 seconds guarantees a five-second standing-idle hover; each earlier qualifying release has a 12% chance. Lower-screen releases always fall. Hover ends in natural gravity; beginning another drag immediately cancels it.
- **Idle sway:** tiny x/y GDI painting offsets without moving the window or collision feet. Hovering makes y motion slightly larger.
- **Black afterimage:** a pair of alpha-only black silhouettes sampled from the **same original Capri Modern `idle.png` source frame**, drawn *behind* the main sprite. Appears during two thirds of the visual time cycle; never substitutes for actual sprite data or drag `dangle` art. Does not create/download any new images.
- **Old random poses/events:** ambient `SceneRandomEvents` starts OFF. Manual pose/event options remain **listed but disabled** during physics QA; the existing drag `dangle` and automatic gravity `perch` are deliberate exceptions. The Settings calibration preview can still display assets. Optional manual test-only override: launch with `$env:SATOU_CAPRI_POSE_EVENTS_ENABLED="1"`. No pose clips or mapping data are deleted.

## Exact sprite mapping preserved

| Role | Original asset | Native metadata | Notes |
|---|---|---|---|
| Modern standing | `idle.png` | 60 frames, 116×384, 24 fps | default Modern body; shadow derives from this |
| Modern blink | `idle_blink.png` | 8 frames, 116×384 | same Modern canvas |
| Modern mouth | `idle_mouth.png` | 5 frames, 116×384 | overlay remains registered with body |
| Classic standing | `idle_legacy.png` | 16 frames, 240×384, 8 fps | never mixed with Modern standing |
| Walking | `walk.png` | 12 frames, 240×384 | existing movement animation preserved |
| Drag/dangle | `dangle.png` | 24 frames, 240px cells | existing behavior unchanged |
| Sitting on a window | `perch.png` | 60 frames, 196×384 | previous support pose reused on collision |
| Lying down | `laydown.png` | 60 frames, 372×250 | not triggered by gravity |
| Legacy full-body glitch | `glitch.png` | 10 frames, 240×384 | distinct from new visual-only shadow aura |

Asset root on Windows:
`workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites/`.
No licensed artwork is copied or committed.

## Not completed in V1

- **Desktop file/icon collision** needs a separate, correct Windows Shell desktop-icon geometry adapter, including icon visibility, refresh/sort, monitor/DPI coordinates and no filename/content collection. It is not implemented by `TryGravityLedge`, which sees **application windows only**. Never treat icons as generic app windows.
- Sound effects/audio mixing; per-effect volume/cooldown; camera sensing; physics collisions against other avatar widgets; full body 2D rigid-body simulation; and new artist-drawn glitch/idle clips.
- Persistent slider-based tuning UI for gravity, hover and aura. These first-pass constants are fixed for Windows validation.
- Runtime animation quality and CPU measurements are **not established** from a GitHub commit or synthetic smoke alone.

## Windows acceptance instructions

1. Select **Capri Desktop → Modern** in Settings (a saved Classic choice is intentionally respected).
2. Keep scene random events and manual pose events OFF for this pass. Start with a local test profile/workspace and a regular window, without changing your own documents.
3. From repo root:

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v1-capri-modern-physics-aura
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

4. Drag Capri to the center upper half, release, and confirm falling to taskbar/work-area bottom. Repeat three upper-half releases within 15 seconds to force a ~5 second hover, then confirm natural falling. Drag again during hover to interrupt.
5. Drag across a real app window titlebar. Confirm landing/perch only if falling across its top, and movement follows the supporting window. Close/minimize the support; confirm graceful fall and no jump to dock.
6. While holding/dragging, verify `dangle` animation, original facing and movement have **not changed**. Verify seated drag/hold rest still works. Check left/right monitor, 100%/150% DPI, and edge cases with maximized/fullscreen apps.
7. Observe small idle sway and frequent subtle black afterimage **behind** Modern, with no Classic/CapriCore flash or mouth-overlay misalignment. Test voice speaking, chat and teleport to ensure new effects don't obscure active states.

To temporarily compare with the previous avatar physics, set `$env:SATOU_CAPRI_GRAVITY_ENABLED="0"` in the launching PowerShell session; this bypasses physics/sway but does not disable the separate Modern shadow renderer.

**Release gate:** Windows .NET 10 build + smoke + Python regressions, manual avatar run, and user approval. Do not merge to main or label the feature complete based solely on synthetic checks.
