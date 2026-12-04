# S11-D3C2 — Capri Random Events, Four-Way Movement and Native Teleport FX

## Scope and baseline

Builds on `feature/s11-d3c1-emote-events` without changing the Python voice/LLM pipeline, chat bridge, microphone permissions, tool-control permissions, webcam, or background AI actions. Source review is based on the Capri Desktop repository (https://github.com/lachydotmcg/capri-desktop), particularly its 240×384 classic `leave.png` and `arrive.png` sprite strips and bounded desktop motion. Original Capri material is noncommercial under PolyForm Noncommercial 1.0.0 and requires attribution: Required Notice: Copyright 2026 Lachy (https://github.com/lachydotmcg). No PNG files are vendored by this patch.

## Changes

1. **Separate Settings pages**: `Appearance` keeps model-independent selection, size, FX shared across other models, and manual motion. New `Capri` page holds Capri pose family, lip movement, native walk facing, Capri-only dock FX style and classic leave toggle. New `Random Events` page holds only Capri automatic behaviors. The general `Behavior` page retains user/voice events and idle blink, without the random event section.
2. **Idle glitch cadence**: master Random Events remains **OFF** by default. Once enabled, a dedicated short glitch timer (default about every **12 seconds**, user range **5–180 seconds**, ±20% jitter) triggers optional `glitch.png` only while the avatar is idle and no panel or voice action is active. It does not require enabling teleport or movement.
3. **Random four-way movement**: separate opt-in Random Walking (default OFF). A bounded random step chooses left/right/up/down, distance **40–400 px** and speed **80–480 px/s**, within user-configured min/max pairs; the schedule defaults to **65 seconds** with adjustable **15–360 seconds**. Monitor borders, voice priority, visibility, dragging and existing animations remain enforced. Blocked directions are retried at most three times before skipping; no offscreen hops, OS input or LLM-driven motion.
4. **Other random events**: sleep, dance, glitch, taskbar/window perch, laydown and optional random teleport continue with their independent 30–360s schedule. Random window scanning remains separately opt-in. There is no extra background thread or network service.
5. **Capri Classic teleport**: if original `leave.png` and `arrive.png` validate, random teleport now plays **leave (12 frames × 15 FPS = 800 ms)**, relocates invisibly exactly at the transition boundary, then **arrive (14 frames × 15 FPS = 934 ms)**. The existing Capri Glitch overlay may appear simultaneously. Capri Modern or missing/invalid optional strips retain the safe opacity-only fallback; other models remain unchanged.
6. **Right-click recall**: a short right-click on the recall button now runs the exact **RecallOut** animation/FX policy used by regular recall, but ends **hidden at the dock** instead of playing RecallIn. Left-click keeps the existing behavior (recall/show/hide according to dock settings). If FX is disabled, Static mode is active or voice blocks transitions, quick recall-hide remains immediate.
7. **Cancellation and migration**: disabling the random movement master or walking option stops a current automatic step. Voice, dock recall, drag, closing and Static mode can cancel active random teleport. Old `behavior-preferences.json` files load with safe defaults, and all new values are validated and persisted; low/high ranges synchronize visually.

## Windows testing

```powershell
git fetch origin
git switch --track origin/feature/s11-d3c2-capri-random-events-fx
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

## Manual visual acceptance

1. Confirm sidebar shows **Appearance**, **Capri**, **Random Events**, **Behavior** as distinct pages. Verify original model appearance, custom FX, chat and voice controls still work.
2. Select Capri Desktop Classic, ensure local `leave.png`, `arrive.png`, `glitch.png`, `walk.png` are present. Hold right click on avatar/recall for emotes; short right-click avatar should open chat.
3. Move the avatar away from dock. Short right-click recall: look for the configured recall FX/Classic leave, then hidden state at dock; no intermediate idle flash. Short left-click recall should retain previous summon/recall behavior.
4. Use emote **Teleport ke tempat acak** several times. With Capri Classic and valid source strips, check **leave → invisible relocation → arrive** and final idle, perch or sleep. Test near monitor edges and across multiple monitors. Switch Capri Modern to verify safe fallback.
5. In Random Events, enable master and idle glitch, set 5–12 seconds. Close Settings/chat and leave the avatar idle. Glitch should recur without voice or other model permissions; 5 seconds should feel noticeably more frequent than 30 seconds.
6. Enable random walking (separate toggle), choose 15-second schedule, minimum distance 60 / maximum 240 and min speed 120 / max 320. Close panels, observe all four axes; no boundary crossings or walking leg sprite during vertical motion. Disable random walking mid-step; it should stop.
7. Adjust minimum past maximum in distance/speed rows; both UI widgets should match the persisted corrected range. Restart, reopen page and confirm all values persisted.
8. Disable master; random actions should stop. Re-enable, then test F9 voice activity, chat open, drag, hide, manual emote, Eco and Static. No random action should interrupt active user activity or move another model.
9. Run regression: manual left/right movement and directional idle, seated talking, taskbar/windows perches, Capri Glitch/Electric transit, F7/F8/F9 and text chat.

## Limits

No full collision/gravity/occlusion engine. Random vertical movement is a bounded 2D repositioning animation, not physical climbing. Capri Modern stays on a fallback teleport because the original 240×384 leave/arrive would mix incompatible sprite families. The new branch was reviewed structurally and includes portable smoke tests, **but Windows build and visual results remain unverified until tested locally**.
