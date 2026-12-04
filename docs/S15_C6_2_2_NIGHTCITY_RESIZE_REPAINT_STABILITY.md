# S15-C6.2.2 — Night City All Chat resize/repaint stabilization

**Branch:** `feature/s15-c6-2-2-nightcity-resize-repaint-stability`  
**Base:** `feature/s15-c6-2-1-allchat-single-all-toggle`  
**Owner screenshot:** 26 November 2026; when Capri's **All Chat → Semua** is made much taller, repeated white/pink L-shaped diagonal/horizontal trails appear along the **left, right and bottom** borders of its answer body. The header, buttons, and read-only empty-message text were visible. The user explicitly requested this visual fix and continuing S15.

## Root cause inferred from the checked code (requires Windows visual verification)

`ChatPanel.RoundedPanel` used a **new native `Region` per size change**, and `OnPaint` drew a new 8px chamfered outline without explicitly painting over the old frame pixels. Windows can preserve earlier child-window pixels during incremental resize; old chamfer outlines are then left inside the expanded answer surface. The screenshot's repeated marks follow successive bottom-edge positions. This explanation is grounded in the rendering code and screenshot; it is not a remotely reproduced native WinForms trace.

## Changes

1. **Per-frame pixel clearing:** for Capri Night City only, `RoundedPanel` no longer sets a changing native child `Region`. It clears every current panel paint surface to its parent shell background, then paints the entire chamfered fill, one border, and one neon top rail using the *current dimensions*. Composer/body input regions retain their original padding and controls. Satou continues to use the legacy rounded region.
2. **Full resize redraw:** enable WinForms `ResizeRedraw`, double buffering and consistent background painting for both the top-level Capri panel and its nested panel surfaces. An explicit final `OnResizeEnd` update invalidates the complete form and its children.
3. **Old + new dirty rectangle:** after changing child-panel size/position, invalidate the union of its previous and current bounds on the parent. This erases older edge pixels even when the window shrinks or a docked panel is moved.
4. **Stateless chamfer geometry:** new `CapriNightCityFrameGeometry.ChamferPoints` produces eight valid corners using current bounds; both form and nested Night City panel use it. The pure `RequiresNativeChildRegion` policy freezes the rule that Capri uses paint-only chamfers, while Satou may keep its previous native region.
5. **Smoke coverage:** the desktop smoke project links the helper; deterministic checks cover small/large frames, changing right/bottom bounds, a negative-X monitor and tiny frames, plus the no-native-child-region contract. These tests do **not** replace a real Windows screenshot/resize test.

## What this milestone does NOT change

- All Chat's **Single / Semua** control, `< / >` navigation, read-only assistant-only list, scroll track, or state
- Chat's active text input and existing trusted request and tool-confirmation pipeline
- Capri bubble's **accepted C5.7** compact/expanded layout, justified latest paragraph, attached expand tab or four-direction tails
- Satou dark-minimal theme and controls, behavior/physics, memory, voice, local/cloud model/provider, privacy rules or any owner JSON/`.env`.

`Belum ada jawaban untuk ditampilkan.` is the preexisting safe empty-state message when this in-memory GUI currently has no answer turns. It is unrelated to border repaint and is **not** evidence of a history-recovery fix in this branch.

## Windows acceptance procedure

Review local status and preserve all untracked owner files. Do not run `git clean` or `git reset --hard`. Visual settings backup/rollback: [S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md](S15_C5_7_ACCEPTED_BASELINE_RECOVERY.md).

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c6-2-2-nightcity-resize-repaint-stability
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Open Capri → **All Chat → Semua**. Resize the window slowly from 330×180 to approx. 550×600 and taller, including several back-and-forth shrink/grow cycles; check **all edges** for old chamfer trails. Verify one clean border and one neon top rail even if there are no answers.
2. Repeat in **Single**, with one long reply and many replies. Scroll through the combined answers and toggle Single/Semua while resized; no trailing outlines or content loss.
3. Try Capricorn and Cyberchip themes, and DPI 100%/150% if available. Move the window to another monitor (including a negative-X monitor when available) and repeat resize.
4. Ensure close/reopen, keyboard focus, Chat input draft, All Chat read-only controls, hover toolbar and Chat Settings still work. Confirm acceptance C5.7 bubble appearance, its expand behavior and tail positioning unchanged.
5. If a resize artifact remains, supply **build/smoke output plus new screenshot**, and compare against the branch directly before this change. Do not remove the stabilized C5.7 checkpoint.

**Validation status:** GitHub source update and structural/pure smoke assertions only; **Windows .NET build, smoke, interactive resize and visual QA are not verified in this environment**. C6.2.2 is therefore **not yet owner-accepted**. Previous C6.1–C6.2.1 still require their individual Windows validation.

## Next after acceptance

Continue S15 panel QA (empty/current-session history, panel resize, scroll, focus, draft preservation and tool confirmation). A real hover microphone bridge remains a separately authorized later phase; **do not start Groq/Ollama/model changes**, which the owner explicitly deferred.
