# S11-D3B1 — Smooth Walking and Pose Transition Refinement

## Baseline

Owner recorded Classic Capri walking on Windows and asked for smoother movement and walk→idle transitions. At the previous D3B gate the Windows log showed **278 smoke checks PASS**, desktop build success, and successful \`python main.py --voice --avatar\` startup. That confirms compilation and policy tests, not visual smoothness.

This patch starts from \`feature/s11-d3b-walk-direction-settle\` on a new independent branch, and does **not** modify Python audio, model routing, tool permissions, teleport FX, or avatar artwork.

## Why the old version looked abrupt

1. The timer used the walk sprite's native **12 FPS** as the window-motion cadence, so horizontal position changed at roughly 83 ms intervals even though the user's display recording was 30 FPS.
2. Movement was linearly interpolated; velocity changed immediately from zero to requested speed and back to zero at the endpoint.
3. Classic's **260ms walk-on-top-of-full-idle** fade created an extended visual overlap of two different body poses.
4. Repeated same-direction button presses reset the walk sprite to frame zero.
5. An extremely short edge-constrained step could finish its walk entrance before it had reached full walk opacity.

## S11-D3B1 changes

- Window position and transitions update at **30 FPS (Balanced)** while the native \`walk.png\` artwork continues at **12 FPS**. **Eco stays capped at 6 FPS**, **Static stays disabled**. This only affects active walking or the short settling window.
- Position uses a bounded trapezoidal velocity curve: smooth acceleration/deceleration for up to 150 ms at each end; total distance, end time and configured average px/second remain identical.
- Classic pose entry uses a **110ms** eased blend and natural end uses a **150ms** eased blend, replacing the longer 260ms ghosting window. Between transitions a single walk sprite is rendered.
- Consecutive clicks in the same direction while walking maintain the original walk animation epoch rather than restarting at frame 0.
- End-of-walk captures the actual walk opacity for short/edge-limited steps and never jumps from a partially visible sprite to full opacity at settling.
- Only the existing Classic 240×384 \`walk.png\` is eligible; Modern and other models keep their own family artwork with no cross-family mixing.
- The same opt-in button actions, cancellation rules, monitor bounds, visual-only settings and voice/tool isolation remain unchanged.

## Windows verification

Run from the Satou repository root:

\`\`\`powershell
git fetch origin
git switch --track origin/feature/s11-d3b1-smooth-walk
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
\`\`\`

## Visual test checklist

1. Set **Capri Desktop > Classic**, enable Manual Walking, set Balanced, speed 220 px/s and distance 180 px. Watch start→walk→idle. The body should now move in smaller increments, with a shorter, softer change of pose.
2. Compare walking with the previous D3B branch via a 30 FPS screen recording. Native leg frames remain 12 FPS, but **window movement** should be less stepped.
3. Test 80 px/s and 480 px/s, distances 40/180/400; ensure speed/distance remain accurate and slow long walks do not spend an excessive time accelerating.
4. Start another **same-direction** walk before the previous one finishes; the walk sprite should not visibly reset its cycle.
5. Test very short edge-limited movement near each side of the monitor. No overshoot, alpha popping or abrupt last-frame brightening.
6. Start walking then press **Stop**, drag avatar, change pose/size, press recall or start voice. No residual movement or delayed ghost pose.
7. Compare Balanced and Eco: Eco may look more stepped by design to preserve power caps; Static must reject movement.
8. Test Modern/CapriCore (not the Classic walk sprite) and revisit Electric/Capri Glitch recall, Settings/chat toggling and F7/F8/F9 voice.

## Remaining limitations

These are procedural blends between **different original artist frames**, not interpolated joint/body motion. A few transition frames may still show two silhouettes momentarily. Completely eliminating shape differences requires authored transition/turn sprites or a specialized animation rig. This iteration deliberately preserves imported artwork and avoids resource-heavy ML animation.

**Code checks were performed; Windows build and visual acceptance must be verified by the user.**
