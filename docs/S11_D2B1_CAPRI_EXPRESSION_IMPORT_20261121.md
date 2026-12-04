# S11-D2B1 — Capri Local Expression Import and Pose Adapter

## Diagnosis
The existing ignored user pack has only idle.png and speaking.png. The prior
S11-D2A1 behavior reducer computes expressions, but the original SpriteAssets
loader only selects among five animation phases and never reads those
expressions. The previous 133 smoke checks tested state logic, not the art.

## Audited upstream sources
- Capri Desktop: https://github.com/lachydotmcg/capri-desktop
  Commit cc191246cf10981aa577ca75f460e428f21589ab. Relevant assets are
  in assets/sprites, including arrive, leave, click, grin, blink, dance,
  sleep, various perch and laydown sprites.
- CapriCore: https://github.com/CapriChooms/CapriCore
  Commit 828f27243df3d1b9669cbe1a5d16633b68c1108a. Core publishes
  28 expression PNGs in assets/capri/sprites/v1, eight v2 poses including
  dock-left/dock-right, seven startup intro frames, and other art.

LICENSE.md in Capri Desktop is PolyForm Noncommercial 1.0.0, with mandatory
notice naming Lachy and the private artist. CapriCore LICENSE is GPL-3.0 for
code, but docs/character-assets.md explicitly says rights to contributed
artwork, characters and third-party IP are separate. The two are unofficial
fan projects. Only local private personal testing is assumed. This project
does not redistribute their artwork, claim ownership or transfer permissions.

## Local opt-in import

Stop Satou, then run from your own Windows checkout:

    python scripts/import_capri_visual_assets.py

This clones only fixed, reviewed source commits with Git sparse checkout,
copies inert visual assets to the gitignored workspace, preserves original
source paths and LICENSE/README notices, verifies SHA-256 of every referenced
Core expression/pose/intro frame, and updates the third_party folder without
replacing the original idle.png, speaking.png, or manifest.json.

    workspace/avatar/packs/capri-desktop/third_party/
       capri-desktop/assets/sprites/
       CapriCore/assets/capri/sprites/v1/
       CapriCore/assets/capri/sprites/poses-v2/
       CapriCore/assets/capri/intro-v1/
       CapriCore/assets/default/hanging-cels/

It also includes CapriCore's capri-wave.webp when available. It does not
import voices, fonts, executables or any cloud/tool integrations. The
desktop assets/sprites folder is retained as a local future animation
library; it is NOT automatically treated as compatible with Satou's
five-state manifest. A future optional mapping layer may expose more
animations. No third-party PNG files are committed to the Satou repository.

For existing local source checkouts:

    python scripts/import_capri_visual_assets.py --desktop-source "C:\path\capri-desktop" --core-source "C:\path\CapriCore"

The default online importer refuses unreviewed upstream commits; deliberately
update the pinned revision only after inspecting license and assets.

## Runtime changes

- CapriVisualPolicy converts deterministic local voice/UI states to a
  closed allowlist of Core expression files. Recording maps to attentive,
  processing to thinking, confirming to concerned, click to surprised,
  summon to happy, neutral idle occasionally blinks.
- Speaking continues using Satou's existing animated speaking.png.
- A fixed ground anchor is preserved between expressions. A local cache
  of at most three decoded frames prevents loading all ~43 Core PNGs at once.
  Every accessed image is checked against Core manifest SHA-256 plus the
  expected 1254x1254 canvas dimensions. Bad files fall back to existing
  sprite strips; there is no remote/network runtime loading.
- The original seven-frame intro can play on summon / recall, if present,
  until a voice phase supersedes it; Static Mode does not animate.
- When idle directly beside a vertical dock, the relevant Core dock-facing
  left/right pose can appear. It is a preview pose, not hand physics and
  may require later fine anchor alignment against the custom dock.
- Double-clicking the avatar no longer opens Settings. Dock Menu still does.

## Tests (Windows)

    git pull origin feature/s8-3-supertonic-local-backend
    python -m unittest tests.test_capri_visual_import_s11 -v
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    python scripts/import_capri_visual_assets.py
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python main.py --voice --avatar

Expected 144 desktop preference/policy checks, 54 base dock checks and
optional extra Core render checks when assets have been locally installed.
Manually test default Capri, single/double click, summon after hiding,
vertical dock left/right, F9 recording/processing/speaking, Static Mode,
model switching and desktop restart. The authoring environment cannot
compile WinForms; run the actual tests on Windows and share any errors.
