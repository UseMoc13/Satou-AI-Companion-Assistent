# S11-D3B2 — Idle follows final walking direction

## Background and acceptance baseline

The user confirmed S11-D3B1 movement smoothness. Their Windows log showed **285 portable desktop smoke checks passing**, a successful `.NET 10-windows` build, and a successful `python main.py --voice --avatar` startup. The remaining issue was the avatar returning to its original left-facing idle pose after a rightward step.

## Scope and behavior

- The **original Capri Desktop standing sprite faces left** (unchanged at startup). On an accepted left step, remain unmirrored; on an accepted right step, mirror Capri Desktop standing/idle so the avatar continues to look right **after** motion and settling stop.
- Apply this to both Capri Desktop **Classic (240px)** and **Modern (116px)** standing families; never mix their assets.
- Direction changes are recorded **only when a manual step was successfully started**. Stop, completed settle, idle, voice state and a rejected edge step do not reset the last direction. The setting is intentionally session-local and resets to native left on a new application launch.
- The Classic walk clip continues to respect **Arah asli sprite walk.png** (its independently configurable native artwork direction). If the walk frames look backwards, select the proper native direction in Settings. This does not change the native-left default for the standing body.
- The renderer mirrors the selected standing **body, blink, mouth and matching Classic leave/reaction** in one destination rectangle using the same point-based GDI+ mirror used by the walk renderer. No whole-form transformations: Chat, Dock, text and Windows UI never flip.
- The existing 30 FPS smooth position updates, native 12 FPS walk strip, 110ms start/150ms settle, speed/distance, Eco/Static, teleport and cancellation policies remain unchanged.
- No new AI commands, cloud model, personal data collection, camera/screenshots or background roaming are introduced.

## Windows validation

From the repository root:

```powershell
git fetch origin
git switch --track origin/feature/s11-d3b2-persistent-facing
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

## Visual regression checklist

1. Capri Desktop **Classic**, Balanced, Manual Walking enabled, speed 220, distance 180. Fresh startup idle should face left. Press **Jalan ke kanan**, then allow it to stop; walk→idle should face right, with no orientation snap.
2. While idle facing right, wait, open/close chat, click avatar and start a voice turn. Check both reaction, blink and mouth layers remain correctly mirrored and aligned.
3. Press **Jalan ke kiri** and let it stop; idle should face left again. Repeat sequences right→right, right→left, left→right, and Stop during motion.
4. Walk to an edge and press outward again. A **rejected** step must not silently change the facing.
5. Test Capri Desktop **Modern**. It moves with its own standing animation (no Classic walk overlay) but the idle pose should still follow the previous direction.
6. For Capri Classic, if walking artwork faces the wrong way, change **Arah asli sprite walk.png** to left/right. The idle orientation should still follow step direction.
7. Test opacity transitions, summon/recall with Capri Glitch/Electric, teleport while facing right, resize, drag, Eco/Static, F7/F8/F9 and restart. On restart, facing returns to original left (intentionally no persisted facing field).

## What follows

- **S11-D3C — Desktop edge/dock interactions:** opt-in reactions when near screen edges or dock; safe on-screen placement without spontaneous crossing or automatic roaming.
- **S11-E — Companion usability and performance gate:** visible voice controls (mute, push-to-talk, stop), cancellation integration, accessible status feedback and CPU/RAM/GUI timing measurements. Keep terminal F7 functional.
- **S12 — Resource-aware multi-model routing:** benchmark local/cloud adapters and shared context/capability handling on the RTX 3050 4GB profile, without automatic private-data disclosure.

This document describes source changes. New .NET builds and visual regression are not claimed until the user runs the Windows commands.