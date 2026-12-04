# S11-D2B1.1 — CapriCore catalog schema compatibility repair

## Reproduction (Windows, 2026-11-21)

The user reported that the existing six importer unit tests, 144 desktop
smoke checks, and Satou.Desktop build passed, but
`python scripts/import_capri_visual_assets.py` failed after cloning both
sources:

    FAIL: Unsupported CapriCore catalog: assets/capri/sprites/v1/runtime-sprite-set.json

The imported image files were not yet installed, so the optional artwork
render smoke was skipped. The user's original idle.png, speaking.png and
manifest.json were untouched.

## Verified actual schema contracts

Checked directly against the importer-pinned CapriCore commit
`828f27243df3d1b9669cbe1a5d16633b68c1108a`:

| Source catalog | schemaVersion | Notes |
| --- | ---: | --- |
| assets/capri/sprites/v1/runtime-sprite-set.json | 2 | 28 entries |
| assets/capri/sprites/poses-v2/runtime-poses.json | 1 | 8 entries |
| assets/capri/intro-v1/runtime-intro.json | 1 | 7 entries |

Previous importer and desktop renderer incorrectly assumed all catalogs
were version 1. This was a defect in Satou's integration, not a Git clone
failure or a problem with the user's files.

## Repair

1. Python importer now specifies the *expected version per catalog* and
   prints actual/expected versions when incompatible, without relaxing SHA-256
   validation or accepting unsupported future schema versions.
2. C# optional CapriVisualAssets runtime accepts v2 for expressions and v1
   for poses; intro remains v1.
3. The existing fixture now matches source reality. Added three regression
   tests for mismatched expression/pose/intro schema versions.
4. Verified the selected source visual directories are below importer limits:
   approximately 122 allowed files / 55.3 MiB before small notice files,
   within the 300-file / 180-MiB caps.

## Windows retest

Stop Satou, then run from the repository root:

    git pull origin feature/s8-3-supertonic-local-backend
    python -m unittest tests.test_capri_visual_import_s11 -v
    python scripts/import_capri_visual_assets.py
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python main.py --voice --avatar

Expected: nine importer unit tests, a PASS import confirmation with
verified 28/8/7 catalogue counts, 54 dock render checks plus optional
CapriCore expression/intro validation, and no import SKIP after successful
installation.

Neither the local/private artwork nor voice, memory, tool permissions or
TTS paths are changed by this repair. Importing again downloads the visual
sources into temporary checkout directories before validation; the
importer has not been configured to cache those downloads between runs.
