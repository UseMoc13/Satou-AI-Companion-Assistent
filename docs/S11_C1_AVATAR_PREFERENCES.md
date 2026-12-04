# S11-C1 — Avatar preferences and adaptive idle rendering

**Milestone status:** code committed, **Windows acceptance pending**.

**Prior milestone S11-B:** owner confirmed custom sprite loading, all five
voice phase animations, and runtime controls. Uploaded Windows log:
20 focused tests OK; 1061 Python full regression tests OK (2 skipped);
.NET 10 WinForms build succeeded. S11-C1 changes are newer and require
their own verification.

## What S11-C1 adds

The same optional C# WinForms avatar now keeps purely local visual
settings across GUI restarts. No new AI model, network endpoint, voice
pipeline, memory access, or tool permission is introduced.

- Remembers `chibi` vs `full` profile and separate resized heights
  (chibi 80–600 px; full 300–900 px, bounded by monitor size).
- Remembers last displayed `x/y` position (including negative
  multi-monitor coordinates), left/right anchor and Always on Top state.
- Preferences apply equally to `python main.py --voice --avatar` and
  the standalone WinForms preview.
- Saves only on avatar window close, in
  `workspace/avatar/preferences.json` (already ignored by Git).
- Validates strict JSON schema and a maximum file size of 4 KiB.
  Invalid settings are ignored and defaults used. Symlink/reparse
  paths are rejected for writes.
- Clamps restored position to a connected monitor's working area.
  If the previous monitor is missing, recovers to the primary monitor.
- Adds menu item **Reset position to primary screen**.
- Uses idle sprite FPS (minimum redraw interval 165 ms) instead of
  the previous unconditional 90 ms; when the avatar is minimized or
  hidden, the redraw timer stops. Recording/speaking retain their
  manifest-specified FPS. This reduces UI scheduling work but is
  **not** an independently measured CPU or power improvement yet.

## Test commands (Windows, repository root)

```powershell
git pull origin feature/s8-3-supertonic-local-backend

# New C# schema/monitor tests, no UI or microphone:
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj

# Ensure WinForms still builds:
dotnet build apps/satou-desktop/Satou.Desktop.csproj

# Unchanged Python regressions:
python -m unittest tests.test_avatar_sprite_s11b tests.test_voice_avatar_feed_s11 -v
python -m unittest discover -s tests -q

# Run the same voice-linked app:
python main.py --voice --avatar
```

The console smoke project uses .NET 10 and compiles the actual
`AvatarPreferences.cs` implementation as a linked source file,
with **no external NuGet testing framework or Python dependency**.

### Live UI checklist

1. Start voice + avatar, use right-click to choose Chibi, resize using
   the mouse wheel, drag to another location and close with Ctrl+C.
2. Restart and confirm the same visual mode, size, position and
   Always on Top setting are restored.
3. Switch to Full size, resize to a different value; switch back to
   Chibi. Each mode should remember its **own** height. Restart
   and verify the selected mode and height.
4. Move avatar to a second monitor (if available), close, restart,
   and verify negative coordinates or other monitor position are
   restored rather than defaulting to the primary screen.
5. Disconnect that monitor or alter display scaling (if safe for
   your environment): avatar must be visible after restart.
   Use right-click **Reset position to primary screen** if needed.
6. Minimize or hide the avatar and verify no animation activity is
   visible; restore it and check that idle/speaking animations resume.
7. Confirm F7/F8/F9/ESC and `python main.py --voice` remain unchanged.
   Closing avatar alone must not interrupt voice.
8. Compare CPU time/idle RAM over a comparable duration (e.g., 60s)
   with the prior build. This milestone promises fewer redraw
   callbacks, **not** a specific CPU percentage.
9. In a disposable local environment, write invalid JSON to
   `workspace/avatar/preferences.json`, then launch: it must
   fall back safely without crashing. Do not edit an existing custom
   file without backing it up.

### Preferences format

Example (visual settings only):

```json
{
  "schema_version": 1,
  "mode": "chibi",
  "chibi_height_px": 210,
  "full_height_px": 450,
  "anchor": "right",
  "x": 1450,
  "y": 780,
  "always_on_top": true
}
```

This file never contains transcripts, prompts, screenshots, audio,
personal memories, cloud credentials or permissions. It is never
sent over the existing visual IPC. You may reset visual settings by
closing the avatar and then deleting **only**
`workspace/avatar/preferences.json`. Do **not** delete the
`workspace/avatar/chibi` or `workspace/avatar/full` folders,
which contain your custom artwork.

## Remaining S11-C work (not implemented yet)

- **S11-C2: opt-in subtitles** with an explicit user-visible privacy
  control, bounded text and a separate read-only feed. Today the GUI
  still receives phase-only data; no speech transcripts are sent.
- Advanced cursor hitboxes/per-pixel alpha, DPI-aware layout tests,
  taskbar/tray visibility, and measured performance/soak tests.
- LLM/model context and STT optimization remain separate milestones.

**Acceptance requirement:** owner Windows C# smoke + build + full
regression + live UI persistence verification. Until then, S11-C1
should be reported as *implemented, awaiting Windows testing*.
