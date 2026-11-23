# S11-D2B2 — Split Capri Desktop and CapriCore + configurable expression events

## User feedback
The user's local import successfully installed 122 visual files (55.3 MiB)
from two upstream fan projects. The current Capri Desktop screen was a visual
hybrid: core's static expression PNGs were being displayed on top of the
original Capri Desktop animated strips. This is not an art-compatible mix.

## Two separately selectable character models

1. **Capri Desktop** (`capri-desktop`) remains the existing model and
   intended primary choice. It uses the original local `idle.png` and
   `speaking.png` pack plus the same artist's imported animated
   `blink.png`, `grin.png`, `arrive.png` when available. It does not read
   or draw CapriCore images. The local importer stays in the ignored workspace.
2. **CapriCore** (`capri-core`) is a *virtual* model entry exposed by
   AvatarPackStore when the imported Core schema-v2 catalog is present.
   It uses only CapriCore's static expression/pose/intro PNG files, including
   its own `capri-neutral.png` while idle. It does not load the Capri Desktop
   `idle.png` or `speaking.png` files. Speaking currently shows a static
   Core attentive frame (not equivalent to the animated Desktop mouth).
   Future Core lip sync requires a separate Core-compatible animation.
3. A virtual Core entry avoids copying or rewriting licensed art or making
   a second manifest under workspace/avatar/packs/. It cannot be archived
   with the custom model removal action. While the Core art lives inside
   Capri Desktop's ignored third_party folder, the primary Desktop pack is
   also protected against accidental archive/removal. Other custom packs
   remain removable.
4. Switching models releases the previous assets and preserves existing
   voice/LLM/memory/tool state. Saved preferences with pack_id=capri-desktop
   continue to select the primary original model.

## Capri Desktop animations
The C# loader reads only reviewed original local sprite strips and uses
verified 240x384 frame cells:
- blink 4 frames @ 8 fps, grin 16 @ 8 fps, arrive 14 @ 15 fps;
- walk 12 @ 12 fps (asset recognized but physical walking is NOT yet active).

The four strip dimensions (blink 960x384, grin 3840x384, arrive
3360x384, walk 2880x384) were confirmed directly from PNG IHDRs at the
pinned Capri Desktop GitHub commit. No extra animation textures are decoded until requested. A three
bitmap LRU cap avoids storing all sprites in RAM. Speaking retains Satou's
existing animated speaking sprite. Reaction priority and cooldown remain
managed by CompanionBehavior.

`walk.png` is preparation, not an autonomous roaming implementation.
Actual walking across monitors requires a separate movement scheduler,
screen bounds, dock avoidance, interruption, pause on voice/typing and
user controls; it will be implemented in a later explicit stage.

## Settings → Behavior
Choose:
- Event Rules (default): closed, deterministic rules
- Adaptive Preview: *same safe rules for now*. It is a preference placeholder,
  NOT AI emotional inference. No autonomous actions, screen reading or new
  LLM calls are introduced.

Independently enable/disable reactions for avatar click, summon, chat open,
model switch, recording, processing, confirming, speaking, plus idle blink and
the global reaction master. Voice always keeps its priority even when a voice
visual is disabled. Changing a toggle only affects visual events, never voice
recording/TTS or permission checks. Existing three-boolean behavior JSON
files load with safe defaults for newly introduced fields.

## Storage, licenses, privacy
Original art files remain exactly in the ignored
`workspace/avatar/packs/capri-desktop/third_party/` structure.
No copyrighted images, audio, binaries, fonts, or source from either
upstream project are committed to this repository. Honor the
PolyForm Noncommercial / required notice for Capri Desktop and separate
CapriCore fan-art rights as described in its LICENSE/character-assets docs.
This patch writes only local preference JSON and does not change Python or
the voice pipeline.

## Windows verification
Stop Satou, run:

    git pull origin feature/s8-3-supertonic-local-backend
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python main.py --voice --avatar

Target: 155 desktop settings/behavior checks (11 new), 54 dock checks,
12 CapriCore image/pose checks + 7 intro frames, and four original Desktop
animated clips tested separately when imported.

Manually open Settings → Appearance: look for
"Capri Desktop ★ utama (animated)" and "CapriCore (expressions + poses)".
Check that Capri Desktop remains selected and looks like its original art,
switch to Core and see the distinct neutral face, then back to Desktop.
Test summon/grin/blink from the original Desktop artwork, F9 voice, event
switches, Adaptive Preview selection, restart persistence, and model remove
safety. Existing legacy Satou/other packs should remain unaffected.

Windows .NET compiler and live visual output are not available in the
authoring environment. Report build errors or screenshots for any required
post-test alignment.
