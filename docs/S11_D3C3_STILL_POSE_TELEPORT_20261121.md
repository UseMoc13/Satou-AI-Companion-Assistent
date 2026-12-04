# S11-D3C3 — Stay Still, Recall-Paced Teleport and Proper Capri Pose Sheets

## User verification baseline

S11-D3C2 was verified by the user on Windows with **318 passing portable smoke checks**, successful `.NET 10-windows` build, and normal Satou voice startup. That build reported one nullable warning in the random laydown path, which this patch addresses. **S11-D3C3 has not yet been compiled or visually verified on Windows.**

## Changes

### Context-menu Stay Still toggle

A **Diam · jangan jalan / teleport** checkable toggle appears at the top of Capri's right-hold emote menu. It is session-local and defaults OFF after launch. When ON it immediately stops motion and cancels an in-progress random teleport, blocks manual and random left/right/up/down movement and both manual/ambient teleport, and blocks ambient perch/laydown relocation. Pure in-place visuals (glitch, sleep, dance) remain permitted. Turning it off resumes only opt-in scheduled movement; no queued movement is replayed. Voice/chat and recall/hide remain available.

### Reused recall teleport settings

Random-position teleport now calls the **same display-only `DockTransitPolicy.Style(..., "recall")` and `DockTransitPolicy.DurationMs(...)`** already used for recall. Therefore Capri FX style, colors, speed preset (Fast 140ms, Normal 360ms, Dramatic 800ms in Balanced) and custom duration apply consistently. The prior unconditional 680ms fallback and 1734ms two-strip cycle no longer dictate random teleport speed.

In Capri Desktop Classic, optional original `leave.png` is frame-sampled into the first half of the selected duration. A **manual** random-position teleport may use matching `arrive.png` in the second half. An **ambient automatic teleport skips arrive entirely** and fades directly to its destination pose; Modern and unavailable clips use the normal same-family opacity transition. The actual relocation is performed while opacity is zero. FX overlays are optional and failure to compose them does not cancel motion. Style Off means an immediate safe relocation. This is a bounded visual transition; it does not use AI or desktop input permission.

### Preserve position through vertical movements

Manual **Naik/Turun** now cancels a perch without resetting to DockSpawn, starts from current window coordinates, and uses the current display's **Bounds** so movement originating near a window edge or taskbar does not jump back to the old ground level. Existing direction, speed, smoothing, and bounded monitor constraints remain.

### Adjustable lifetime and random delay intervals

The new **Random Events > Durasi Pose** controls persist **Sleep, Perch, Laydown = 5–600 seconds** separately. These apply to both manually triggered emotes and ambient pose changes; expiry restores a safe standard pose/position. The existing random walk distance and speed already support editable minimum/maximum values; this milestone also adds **random movement wait min/max**, each 15–360 seconds. Existing old settings with a 15-second interval still load safely.

### Matching glitch poses and PNG inspection

Independent idle glitch may also trigger while **perched** or **lying down**, using `perch_glitch.png` or `laydown_glitch.png`; when the ~667ms effect ends, the exact prior pose and its remaining lifetime resume. A missing artist sprite simply disables that optional reaction rather than showing an upright sprite in the air.

The original upstream current desktop art is not laid out exactly as the older Quest `clips.json` example:

| Sprite | Verified desktop PNG geometry | Loader treatment |
| --- | --- | --- |
| `perch.png` / `perch_talk.png` / `perch_music.png` | 11760×384 | 60 frames × 196×384, **one row** |
| `perch_glitch.png` | 2880×384 | 10 × 288×384 |
| `laydown.png` / `laydown_talk.png` | 22320×250 | 60 × 372×250, original 0.85 render scale |
| `laydown_glitch.png` | 4400×250 | 10 × 440×250 |
| `click.png` | 2880×144 | **Not** an avatar clip |
| `form.png` | 5184×516 | **Not** an avatar clip |

Upstream `mods/MODDING.md` states explicitly that mouth shapes, **ribbon drawings (`form.png`)** and **click (`click.png`)** are not time-based frames. `app/Ribbons.cs` identifies `form.png` as **Qewiw's drawings for the ribbon-based transformation on arrival**. Neither is a regular animation clip in `Pet.Clips`; they are **not played as body sprite strips**. Implementing the original click art or ribbon composer is a distinct follow-up requiring their proper composition semantics, not arbitrary 15 FPS frame slicing.

## Rights

Source: https://github.com/lachydotmcg/capri-desktop

Required original notice: Copyright 2026 Lachy (https://github.com/lachydotmcg). Capri material is under PolyForm Noncommercial 1.0.0 and additional attribution for the original artwork applies. This patch does not vendor or redistribute upstream PNG assets.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/s11-d3c3-still-pose-teleport
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

1. Right-hold avatar or recall → check **Diam**. Test left/right/up/down, manual teleport, random walking and ambient teleport; movement and teleport must be suppressed, while manual emotes, chat, and recall still work. Uncheck Diam and verify normal controls resume.
2. Set Capri FX Style and Speed in **Appearance / Capri** (depending on control), run manual **Teleport ke tempat acak** at Fast, Normal, Dramatic and custom duration. Compare FX style/color and perceived timing with normal RecallOut. Repeat on Capri Modern.
3. With random teleport enabled, close Settings and wait for an automatic teleport; check that it **does not play `arrive.png`** after relocating, including after a landing into perch/sleep.
4. Move Capri manually **Naik, Naik, Turun** (and after a perched position). Each new move starts from the last position with no reset to the dock. Test near taskbar and upper screen bounds on all monitors.
5. Configure three pose durations separately (e.g. Sleep 10s, Perch 15s, Laydown 20s). Trigger each from the emote menu; return to standard pose near the intended time. Test timer behavior during voice and position changes.
6. Set random movement wait between e.g. 15 and 35 seconds; speed 120–320px/s and distance 60–240px. Verify varied intervals and varied step parameters. Toggle Diam during a step, then disable Random Events.
7. In a perch or laydown, enable frequent idle glitches (e.g. every 5 seconds) and check the correct `perch_glitch.png` / `laydown_glitch.png` with return to the previous pose. No upright sprite flash.
8. Check optional sprite import; perch and laydown should no longer be excluded due to the obsolete Quest sheet layout. If a clip does not render, verify local file paths, dimensions, memory constraints and accessibility. Test F7/F8/F9, drag, chat and dock FX for regression.
9. Confirm C# nullable warning from D3C2 is absent and the smoke test suite passes.

## Constraints

No physical gravity or compositor occlusion tracking is introduced. The `Diam` toggle is session-only; restarting Satou resets it to OFF. Original Capri ribbons and click art are intentionally not reproduced from uncertain timing metadata. Full Windows UI validation is required before this stage can be considered complete.
