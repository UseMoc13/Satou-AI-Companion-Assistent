# S11-B — Local chibi/full-size PNG sprite system

**Status:** implementation committed; Windows build/live acceptance pending.
Prior milestone **S11-A passed owner Windows checks** (24 focused tests,
1049 full Python tests, 2 skipped, successful .NET 10 build, live
phase/size/close behavior confirmed). This is NOT a claim that S11-B
itself has been tested on Windows.

## What this adds

- A **real image-based renderer** using local transparent **8-bit RGBA PNG
  sprite sheets**, with separate `chibi` and `full` asset profiles.
- Per-phase animation strips: `idle`, `recording`, `processing`,
  `confirming`, `speaking`. Only `idle` is required; absent
  optional states use idle. The voice feed remains **phase only**.
- Frame count and FPS in a JSON manifest, plus a ground anchor and
  aspect-ratio-preserving scaling. Repositioning/resizing continues to
  work, including mini 80px and larger chibi sizes.
- **Fail-safe fallback**: when a manifest or image is missing/invalid,
  WinForms draws the old original geometric character.
- **Reload local sprites** right-click menu entry; artwork not bundled
  into Git or copied from Capri.
- No new Python packages, model weights, image generation service,
  network listener, tool commands, microphone permissions or cloud API.

## First Windows test — no artwork required

From the Satou repository root:

```powershell
git pull origin feature/s8-3-supertonic-local-backend

# Make original, local-only test artwork in workspace/avatar/chibi/
python scripts/generate_avatar_demo_s11b.py --mode chibi
# Optional independent high-resolution demo profile:
python scripts/generate_avatar_demo_s11b.py --mode full

# Validate both without decoding images, external packages, or model access:
python -m satou.desktop_bridge.sprite_manifest workspace/avatar/chibi
python -m satou.desktop_bridge.sprite_manifest workspace/avatar/full

python -m unittest tests.test_avatar_sprite_s11b tests.test_voice_avatar_feed_s11 -v
python -m unittest discover -s tests -q

dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

The script refuses to overwrite existing files unless **you explicitly
specify `--overwrite`**. Don't use `--overwrite` after replacing demo
files with your own artwork. All generated files are under
`workspace/` and are already ignored by Git.

**Chibi mode** loads `workspace/avatar/chibi/manifest.json`.
**Full-size mode** loads `workspace/avatar/full/manifest.json`.
Both profiles can be swapped while the same VoiceEngine conversation
continues; neither mode loads another LLM. Before either profile
exists, the old geometric avatar remains the fallback.

## Custom-art manifest format

Each mode gets its own folder and `manifest.json`:

```json
{
  "schema_version": 1,
  "frame_width": 160,
  "frame_height": 200,
  "anchor_x": 80,
  "anchor_y": 195,
  "animations": {
    "idle":       {"file": "idle.png", "frames": 4, "fps": 6},
    "recording":  {"file": "recording.png", "frames": 4, "fps": 12},
    "processing": {"file": "processing.png", "frames": 4, "fps": 6},
    "confirming": {"file": "confirming.png", "frames": 4, "fps": 6},
    "speaking":   {"file": "speaking.png", "frames": 4, "fps": 12}
  }
}
```

With this example, `idle.png` is **640 x 200** pixels, consisting
of four 160 x 200 frames placed horizontally with **no padding
between cells**. Draw each frame on a fully transparent background,
with the character's feet at approximately **(80, 195)**. Keep that
anchor identical across all animations so the avatar doesn't jump.

For full-size Satou, you may use a higher-resolution frame (e.g.
320 x 400 or 768 x 1200) with an independent manifest. A larger
mode is not merely enlarging a small raster sprite.

### Restrictions / safety

- PNG must be **8-bit RGBA** (color type 6), with a genuine IHDR.
- Flat filenames only: letters, numbers, hyphen, underscore, period,
  ending in `.png`; no absolute paths, traversal, URLs or code mods.
- Per-frame width/height 1..2048; total sheet width ≤8192,
  height ≤4096 and ≤8,388,608 pixels; PNG file size ≤16 MiB.
- 1..64 horizontal frames; **1..30 FPS**; manifest ≤16 KiB.
- Only the five supported voice states can appear; `idle` is required.
- No sprite PNGs, personal voice clips or third-party fan assets are
  uploaded to Git by the application.
- `anchor_x` in 0..frame_width, `anchor_y` in 0..frame_height.
- Loading a local asset does not authorize desktop automation.
  F7/F8/F9 and TARGET/YA tool approvals remain in Python.

The Python validator checks the manifest and PNG metadata. WinForms
also checks schema, path, image dimensions, decode safety and size.
User-supplied artwork should be kept local and backed up separately.

## What to test

1. Without `workspace/avatar/chibi/manifest.json`, run
   `dotnet run --project apps/satou-desktop/Satou.Desktop.csproj`.
   The **original geometric** fallback must still appear.
2. Generate demo chibi art and choose **Reload local sprites** in
   the avatar right-click menu: the demo **sprite** replaces the
   geometric placeholder. Idle sprite cycles, blink appears.
3. Toggle Chibi/Full-size; the full profile should use its separate
   larger sprite if generated, otherwise geometric fallback.
4. Resize to 80px/200px/400px (chibi) and 450px/800px (full,
   subject to monitor size); no body distortion or cut-off.
5. Run `python main.py --voice --avatar`; compare visual states
   during F9 record, F9 stop, optional F8 confirmation and TTS speaking.
   The corresponding sprite strip must animate.
6. Rename a test PNG or temporarily corrupt **only the disposable
   demo manifest**; reload to verify safe fallback, no crash. Restore
   with `--overwrite` *only if no custom art needs preserving*.
7. Close the avatar during voice; voice must remain unaffected.
   Ctrl+C must clean up the avatar child process.
8. Observe CPU/RAM and voice response speed relative to the previous
   geometric-only avatar. Report any stutter, DPI issue, transparent
   halo or GDI resource leak.

## Recommended original Satou art workflow

1. Produce an original character sheet: proportions, hair, outfit,
   colour palette, chibi and full-size representations.
2. Create PNG layers/animation cells in Krita, Aseprite or another
   editor, retaining editable source files in your private design
   workspace.
3. Export horizontal RGBA sprite strips, one file per voice state,
   and place them under `workspace/avatar/chibi/` or `.../full/`.
4. Adjust frame dimensions, FPS and anchor in the manifest.
5. Validate locally, then click **Reload local sprites**.
6. If experimenting privately with Capri Desktop artwork, respect its
   PolyForm Noncommercial 1.0.0 attribution and separate fan-art rights;
   do not commit borrowed character/voice packs into Satou's repo.

## Known limitations

- Demo art is simple **procedural placeholder art** rather than the
  final hand-drawn Satou character.
- Only horizontal sprite sheets, one layer per animation, 30 FPS max.
- Sprite animations reflect whole voice phases, **not phoneme-level lip
  sync** or playback waveform volume.
- `TransparencyKey` is still the WinForms preview mechanism; true
  per-pixel layered window/hitbox and advanced multi-monitor behavior
  are future milestones.
- No persistence of avatar position, selected profile, or size yet.
  No Live2D, custom shader, camera or screen observation is added.

**Next gate:** owner Windows build + tests + live sprite animation
checklist. After acceptance, proceed to S11-C (saved settings,
subtitle display consent, lower-idle animation resource budget).
