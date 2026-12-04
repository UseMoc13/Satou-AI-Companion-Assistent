# S11-D2B6 — Dock teleport FX + no-idle-flash recall

## Observed source bugs
1. RecallAvatar previously moved the visible avatar, called Show, and only afterward installed avatar.summoned. A one-frame idle flash could appear on displaced recall.
2. Classic click used BlendToIdle at the end of grin, visibly fading the sprite.

## New behavior
- A single existing WinForms animation timer drives a state machine: DismissOut, RecallOut, SummonIn, RecallIn. For recall-hide, the avatar exits at its current position, is hidden, relocates to dock-home with Form.Opacity=0, installs summon visuals before Show, and fades back in.
- Pressing the summon button again cancels a pending exit/recall. New voice phases, drag, dock changes, size/mode changes and character switching also cancel the FX; opacity always resets to 100%.
- Classic click has zero alpha blend, while Classic summon can retain its normal pose-compatible blend.
- Classic uses the 12-frame native leave strip; Modern and other models keep their own body art and fade through Form.Opacity, never mix Classic sprites with 116px Modern pose.
- A one-time DockTransitOverlay draws electricity from avatar anchor to the actual summon button (or reverse on summon). Glitch draws pixel fragments. This is procedurally rendered GDI+; it imports no artwork.
- Overlay has WS_EX_NOACTIVATE/TRANSPARENT/TOOLWINDOW and does not block mouse clicks. The window is limited to a bounded box along the path, including negative-coordinate monitors; allocations >6 million pixels are rejected.
- Dock button uses its real screen-center even when the dock rotates; minimized/collapsed dock falls back to its center.

## Settings
Appearance -> TRANSIT / TELEPORT FX:
- Capri Desktop: Off / Minimal fade / Electric link / Glitch teleport. Default electric.
- Other visual models (CapriCore, Satou default, custom packs): same choices. Default minimal fade.
- Scope: All, Summon+Hide, Recall only. Default All.
- Duration: Fast, Normal, Dramatic. Default Normal.
- Intensity: Low, Medium, High. Default Medium.
- The earlier Animate Dock Exit toggle still gates Capri outgoing animation. Static mode bypasses FX and active voice never waits for transitions. Eco receives longer durations to preserve animation at capped FPS.
- Palette profiles: Capri Desktop magenta/violet; CapriCore green/cyan; other packs blue/violet.
Stored in gitignored workspace/avatar/behavior-preferences.json as validated visual-only preferences; old settings migrate with defaults.

## Safety and scope
Visual-only presentation. No new tools, voice permissions, STT/TTS processing, network, AI inference, raw audio, transcript storage, downloadable assets or third-party art bundled in Git.
The overlay runs only while a transit is active and is disposed at completion/cancellation. Multi-monitor allocation is bounded; failed visual effects cannot prevent voice/dock actions.

## Windows validation
Stop Satou, then run:

    git pull origin feature/s8-3-supertonic-local-backend
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python -m unittest tests.test_gui_text_chat_s11c -v
    python main.py --voice --avatar

Expect 238 desktop preference/state smoke checks, 54 baseline dock checks, imported-art checks and the new FX GDI render checks. Windows .NET compilation and live visuals still require user-side verification.

Manual checks:
1. Drag avatar away from dock, use recall-hide, verify exit at old position and incoming at home without idle flash.
2. Trigger hide and press summon twice rapidly. The avatar must stay visible, not semi-transparent or inaccessible.
3. Classic click reaction must not fade at the end. Modern body must never switch to a 240px pose.
4. Test electric/glitch and scopes on both Capri Desktop and a different model.
5. Check vertical/collapsed dock, negative monitor coordinates and moving the dock during transit.
6. Check Static, Eco, F9 during transit, ESC after cancellation, and saved settings across restarts.