# S11 — Teleport / Recall FX v2

## Scope

Desktop-only procedural effects for Summon, Hide and Recall. No change to LLM, speech, tools, memory or avatar assets. Preferences stay in workspace/avatar/behavior-preferences.json.

## New settings — Appearance > Transit / Teleport FX

- Style: Off, Fade, Electric, Glitch or Electric + Glitch (Hybrid), separately for Capri Desktop and other model packs.
- Scope: All, Summon + Hide, or Recall only.
- Fast 140 ms, Normal 360 ms, Dramatic 800 ms per phase (Balanced). Eco min 220 ms or 1.25x. A moved-avatar Recall has exit then entrance phases.
- Optional custom duration: 100–1800 ms per phase, overrides preset.
- Capri Classic leave.png: native 12 frames still take at least 800 ms (1000 ms Eco). Fast or a short custom duration bypasses Classic leave for a short fade. Longer custom duration can retain native leave.
- Colors: primary and secondary, custom #RRGGBB via ColorDialog or Auto per active avatar pack.
- Electric geometry: Clean, Jagged, Fractured or Chaotic; 1–6 lines; width 1–6; jitter 0–100.
- Glitch strength: 0–100 for pixel strips and scan fragments. Burst: toggle endpoint halo.

The transparent overlay is clipped to an 88 px route corridor, reducing large empty layered-window surface exposure that could manifest as white flashes when Recall spans far positions. Background repaint is suppressed. Out-of-bounds overlays fail closed without stopping avatar transitions.

## Validate on Windows 11 (.NET 10 SDK)

    git fetch origin
    git switch -c feature/s11-teleport-fx-v2 --track origin/feature/s11-teleport-fx-v2
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python main.py --voice --avatar

## Manual regression checklist

1. Drag avatar away from dock. With Fast, press summon; expect brief exit and entrance without idle flashes. Repeat Capri Classic/Modern.
2. With Dramatic, trigger recall 10+ times from top-left, bottom-right and secondary monitor/negative screen coordinates. Check for any white flash.
3. Choose red/blue custom colors, Electric and Hybrid. Switch Auto and restart; confirm colors and other settings persist.
4. Compare Clean/Jagged/Fractured/Chaotic and Glitch strength 0/50/100, line count 1/6, width 1/6; ensure no fullscreen flashes/freezes.
5. Enable custom 100/250/900/1800 ms; disable it to restore presets. Check original Classic leave behavior in Normal and Dramatic.
6. Check voice F7/F8/F9, typed chat, avatar dragging, hide and summon, dock orientation, Eco and Static.

GUI WinForms could not be executed in the Linux tool environment; build and visual test require the user's Windows setup.
