# S11-D3C5 — Natural Pose, Dangle Drag, Window Ledges and Recall FX

## Baseline and scope

Based on branch feature/s11-d3c4-scene-drag-facing. The user's D3C3 Windows log confirmed 328 smoke checks passed and a clean Windows build; D3C4 and D3C5 are not yet Windows-verified. This milestone does not alter Python voice, STT/TTS, LLM, desktop input permissions or chat protocol.

## Implemented

- **90% pose art:** Original perch (including speaking/glitch), laydown (including speaking/glitch), sleep/wake and dangle are painted at approximately 90% of the established standing size, maintaining original PNG aspect ratios rather than stretching 250px lying art. Drawing keeps the visual foot point inside the transparent form.
- **Lower taskbar baseline:** The seated anchor is based on 140 source pixels rather than the previous 101, plus a 22px taskbar adjustment when allowed by the physical screen bounds. The attached actor remains draggable and visible.
- **Nearest eligible window:** Enumerates only visible, suitable external window rectangles. Rejects minimized, maximized, fullscreen-like, too-small and windows too close to the top edge (<96px). The window must also have physical headroom for this avatar height. Chooses closest eligible ledge rather than first in Z order. Follow-up position checks retain horizontal alignment. No window names, content, pixels or accessibility text are read.
- **Drag dangle:** Idle transitions to original dangle during an actual mouse hold/drag, not on release. Perch/laydown can slide horizontally while retaining their pose; an upward lift of 40px switches to dangle during the drag. Release after dangle returns to idle with facing retained. Horizontal drag direction updates facing (left-to-right = right, right-to-left = left). A vertical-only drag never changes facing.
- **Walking art:** The original 12-frame Capri Desktop walk.png strip is now drawn during horizontal movement in Modern and Classic, subject to validation of the user's local source art. Normalized height and walk entrance/settle preserve existing physics; vertical movement uses unchanged facing and no leg-walk clip. This may reveal artist-style anatomy differences between Modern and Classic while walking.
- **Recall FX for teleporting emotes:** Manual and ambient perch/laydown to taskbar or app window use exactly the same visual teleport style, duration and colors as recall, via the existing scene teleport pipeline. A seated landing skips upright arrive.png and paints the destination pose during the final FX fade, reducing idle-frame flashing. The user may select Off to disable visual FX.
- **Regression policy tests:** Pose size, safe normal-window eligibility, drag dangle rules, nearest ledge target and geometry.

## Original assets and rights

No upstream PNG files are redistributed. Original project: https://github.com/lachydotmcg/capri-desktop . PolyForm Noncommercial 1.0.0 and original art attribution apply; required notice: Copyright 2026 Lachy.

## Windows verification

Commands:

    git fetch origin
    git switch --track origin/feature/s11-d3c5-natural-pose-surface-fx
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python main.py --voice --avatar

Visual checklist:

1. Choose perch/laydown/sleep. Check ~90% standing-scale size, pose lower at taskbar, no clipped feet.
2. Open two lower-position nonmaximized windows, choose perch/laydown on nearest window, move the chosen window and verify following. Try maximized or near-top windows: rejection is expected.
3. Drag from idle: the dangle strip appears while the button is held and stops at release. Drag while seated along taskbar, then lift upward 40+ px: sitting changes to dangle only after the lift, and release returns to idle.
4. On Capri Modern and Classic, use manual horizontal walk and random walking: verify actual moving walk frames and correct final facing. Vertical movement retains current facing.
5. Set recall style to Electric/Glitch/Fade and test manual + ambient surface emotes. FX must precede relocation; landing immediately appears seated/lying, no upright idle in the final fade.
6. Recheck chat, F9/F8/F7, ESC, voice playback, recall right-click and Always On Top with another app window.
7. Inspect log for new smoke check failures or compiler warnings and review a short screen recording if alignment still needs tuning.

Known limitations: Windows panel stacking, DPI, auto-hide/side taskbars, and window occlusion require further real-device validation. A window without sufficient space above its titlebar is intentionally rejected instead of clipping the avatar. Windows build and visual results for D3C5 remain unverified.
