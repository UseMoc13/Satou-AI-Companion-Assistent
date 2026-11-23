# S11-D2A0.2 — Cyber dock design and scaling

An original industrial data-chip-inspired UI, based on the user's visual
reference. No artwork, character assets, prop scans or new dependencies are
included. Existing Midnight/Light/Violet/Graphite themes remain independent
of the visual character. New Capricorn Inspired and Cyberchip palettes use
beveled outlines, accent rails and contacts, with custom-painted button icons.

Settings > Desktop Dock:
- Theme/design: six presets. Horizontal or vertical.
- Size: Small 85%, Medium 100%, Large 120%, XL 140%, custom 70–180%.
- Opacity 70–100%; hover accent off/low/medium/high. Keyboard focus remains
  visible. No animation timer or pulsing while idle.
- Toggle status indicator, model name and position lock. Existing startup,
  always-on-top, summon and collapse controls are preserved.
- All settings apply live and persist locally. Legacy files retain previous
  values; added properties use safe defaults. Invalid values are rejected.
- Buttons stay native for input/accessibility, with custom drawing. DPI scale
  combines with user scale. Dock movement and resize clamp to monitor bounds; extreme high-DPI/scale combinations fit the available working area without rewriting the requested scale.

Validation: 72 desktop smoke checks expected. Build on Windows and test all
themes, scale endpoints, orientation, collapsed state, name/status toggles,
opacity and lock. Test right/left click menu, recall-hide-show, voice F9 with
avatar hidden, secondary monitor DPI, restart and reset position. No changes
to STT/TTS/model, chat or third-party pack files. Summon/dismiss animation,
audio pulse and custom arbitrary color editing remain future work.
