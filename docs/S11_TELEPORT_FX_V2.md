# S11 — Teleport / Recall FX v2

## Scope

Desktop-only procedural effects for Summon, Hide and Recall. No change to LLM, speech, tools, memory or avatar assets. Preferences stay in workspace/avatar/behavior-preferences.json.

## New settings — Appearance > Transit / Teleport FX

- Style: Off, Fade, Electric, Glitch, Electric + Glitch (Hybrid), or **Capri Glitch**, separately for Capri Desktop and other model packs.
- Scope: All, Summon + Hide, or Recall only.
- Fast 140 ms, Normal 360 ms, Dramatic 800 ms per phase (Balanced). Eco min 220 ms or 1.25x. A moved-avatar Recall has exit then entrance phases.
- Optional custom duration: 100–1800 ms per phase, overrides preset. While enabled, the Fast / Normal / Dramatic dropdown is **disabled** and is restored when Custom is turned off.
- Capri Classic leave.png: native 12 frames still take at least 800 ms (1000 ms Eco). Fast or a short custom duration bypasses Classic leave for a short fade. Longer custom duration can retain native leave.
- Colors: primary and secondary, custom #RRGGBB via ColorDialog or Auto per active avatar pack.
- Electric geometry: Clean, Jagged, Fractured or Chaotic; 1–6 lines; width 1–6; jitter 0–100.
- Glitch strength: 0–100 for pixel strips and scan fragments. Capri Glitch also uses this value for its polygon shapes. Burst: toggle endpoint halo.
- Capri Glitch: original procedural effect based on the provided reference video (bold pink/green ribbons, sharp dark polygon cuts, cyan electric accents, scattering pixel dust). Neon Auto color palette #FF236A / #30FA99, still overridable by both color pickers. All polygons are bounded to the teleport route and rendered into the existing per-pixel-alpha overlay, without fullscreen flashes.

### White-flash repair (2026-11-21)

The recorded white capsule flash was the exact shape of the old overlay
Region, not the avatar sprite. Region + TransparencyKey + an empty WM_PAINT
could reveal uninitialized WHITE window pixels for ~1–2 video frames.

The overlay now uses native WS_EX_LAYERED + UpdateLayeredWindow(ULW_ALPHA)
with a top-down premultiplied 32-bit BGRA DIBSection. No TransparencyKey,
Region or regular Form painting is used. The first transparent+FX frame is
uploaded to Windows *before Show()*; subsequent frames share the same DIB/DC,
avoiding repeated per-frame GDI allocation. A failed native paint suppresses
only optional FX; recall and voice continue working. The original size safety
limit remains in place for giant cross-monitor surfaces.

The 245 desktop smoke tests only exercise portable policies/preferences,
not Windows layered-window composition. Real visual confirmation requires
running on Windows and recording a few recall transitions.

## Validate on Windows 11 (.NET 10 SDK)

    git fetch origin
    git switch -c feature/s11-teleport-fx-v2 --track origin/feature/s11-teleport-fx-v2
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python main.py --voice --avatar

## Window menu toggle behavior

- Left-click dock menu: open Settings; clicking it again hides Settings.
- Right-click dock menu: open Chat; clicking again hides Chat.
- Right-click avatar: open Chat; right-click again hides Chat.
- Left-click avatar: keeps its existing click-reaction behavior.
- Voice-driven auto-open continues using ShowNear and must not toggle a visible Chat closed.
- Explicit chat toggles use CloseChat, preserving voice-dismiss and reopen-mode rules.

## Manual regression checklist

1. Drag avatar away from dock. With Fast, press summon; expect brief exit and entrance without idle flashes. Repeat Capri Classic/Modern.
2. With Dramatic, trigger recall 10+ times from top-left, bottom-right and secondary monitor/negative screen coordinates. Check for any white flash.
3. Choose red/blue custom colors, Electric and Hybrid. Switch Auto and restart; confirm colors and other settings persist.
4. Compare Clean/Jagged/Fractured/Chaotic and Glitch strength 0/50/100, line count 1/6, width 1/6; ensure no fullscreen flashes/freezes.
5. Enable custom 100/250/900/1800 ms; disable it to restore presets. Check original Classic leave behavior in Normal and Dramatic.
6. Choose Capri Glitch on Capri Desktop. Compare width 1/6, jitter 0/100, glitch strength 0/100 and color Auto/custom. Check thick jagged ribbons without white shapes in Fast, Normal and Dramatic. Repeat with CapriCore/other model if desired.
7. Verify Custom duration enables the numeric field and disables the preset speed dropdown; unchecking Custom re-enables the dropdown with the former speed selection intact.
8. Left-click dock menu twice: Settings opens then closes. Right-click dock menu twice: Chat opens then closes. Right-click avatar twice: Chat opens then closes. Cross-check opening Chat via dock then closing via avatar, and vice versa.
9. Check voice F7/F8/F9, typed chat, avatar dragging, hide and summon, dock orientation, Eco and Static. During voice auto-open, ensure Chat remains shown rather than toggling closed.

GUI WinForms could not be executed in the Linux tool environment; build and visual test require the user's Windows setup.
