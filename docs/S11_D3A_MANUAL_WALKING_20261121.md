# S11-D3A — Bounded Manual Walking Foundation (2026-11-21)

## Baseline and scope

Owner validated the preceding S11 teleport FX branch with 248 desktop smoke checks, a successful .NET 10 Windows desktop build and successful `python main.py --voice --avatar` startup. This phase starts from `feature/s11-teleport-fx-v2` and leaves the Python voice/STT/TTS, LLM/model routing, memory, screen tools, permission gates, chat, and teleport FX untouched.

Manual horizontal walking is **OFF by default**. No autonomous roaming, background timer, UI automation, inferred emotion-driven movement or new tool/voice action is introduced.

## Behavior and settings

- Settings > Appearance > S11-D3A Manual Walking: toggle, speed 80–480 px/s (default 220), distance 40–400 px (default 180), buttons **Jalan ke kiri**, **Jalan ke kanan**, **Stop**.
- Walking begins only via one of the explicit buttons. The existing WinForms animation timer advances the motion; movement is time based and constrained to the same monitor working area. The window never crosses display edges or teleports to another monitor.
- Walking stays horizontal, preserving the original Y position. When close to an edge, the movement distance and remaining duration shorten. An invalid/outside starting position fails without movement.
- Classic Capri Desktop can use the original local `walk.png` strip (12 frames at 12 FPS) if present and valid. The 240px walk art is deliberately **not** used on the 116px Modern pose. Other packs retain their existing standing pose while moving until their own approved walk frames are integrated.
- Static mode disables walking. Eco uses reduced rendering cadence (6 FPS maximum) without changing logical speed. When voice becomes active, the avatar is dragged, recall/hide starts, avatar pack/size/pose or placement changes, or walking is turned off, current walking ends immediately.
- Movement uses a pure, deterministic `AvatarWalkController` with start/time/target/bounds policy, and persists only the final/interrupt position. New preferences are validated as a strict allowlist in the existing local visual JSON; legacy files default to walking OFF.

## Windows verification

Run these on the new branch from the repo root:

```powershell
git fetch origin
git switch --track origin/feature/s11-d3a-manual-walking
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

Note: Do not force-switch or delete untracked files; `git switch` preserves unrelated untracked state when it does not conflict.

## Manual smoke checklist

1. In Appearance choose Capri Desktop **Classic**, enable Manual Walking and set 220 px/s, 180 px. Click left and right: observe actual 12-frame walk strip, ground Y stable, no sudden resizing/mixed Modern frames.
2. Switch to Capri Desktop **Modern**, CapriCore or default model. Manual position change still works; no Classic walk.png is drawn.
3. Place the avatar near the left/right edge; move outward. It must stop exactly at the working-area edge without moving to another monitor.
4. Start walking and press Stop; then start and manually drag, press the recall dock, switch character, change pose/height or start F9. Verify no residual drift/timer animation.
5. Switch Balanced/Eco/Static: Balanced 12 FPS walk visual, Eco at most 6 FPS, Static refuses movement. Voice F7/F8/F9, typed chat, response bubble and the existing teleport styles must still work.
6. Disable walking, restart Satou and verify it stays off. Enable and customize speed/distance, restart and verify preferences persist. Default remains disabled on older behavior JSON.
7. Run the portable smoke test. If a build error appears, copy the complete compiler output before making further changes.

## Next gate (not in D3A)

S11-D3B may add left/right facing validation, environment edge/perch rules and optional bounded walking with explicit opt-in only after owner tests D3A on Windows. Natural roaming and camera/screen-dependent behavior remain deferred.
