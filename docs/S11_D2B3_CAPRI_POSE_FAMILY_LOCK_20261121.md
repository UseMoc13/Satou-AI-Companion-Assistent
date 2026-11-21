# S11-D2B3 — Capri Desktop Pose Family Lock & Matching Blink/Mouth

## Problem and verified source

The user's original `capri-desktop.zip` was inspected directly: 53 PNG assets
with two distinct *standing* families. The pinned upstream Capri Desktop
`cross/Pet.cs` implements modern idle using 60 frames of 116×384 @24FPS,
but old `quest/.../clips.json` still documents an older 16-frame 240px idle.
These are not interchangeable. Mixing modern idle (narrow profile) with
legacy grin/blink/arrive (wide three-quarter stance) made Satou appear
to switch bodies/angles when clicked, processing or summoned.

For source geometry, actual ZIP PNGs confirmed:

| Family | Idle | Blink | Mouth overlay | Reaction |
|---|---|---|---|---|
| Modern (default) | idle.png, 60 × 116×384 @24 | idle_blink.png, 8 × 116×384 @24 | idle_mouth.png, 5 × 116×384 @12 | micro-bob, no classic grin |
| Classic | idle_legacy.png, 16 × 240×384 @8 | blink.png, 4 × 240×384 @8 | mouth.png, 5 × 240×384 @12 | grin.png, 16 × 240×384 @8 |
| Classic summon | arrive.png, 14 × 240×384 @15 | — | — | returns to idle_legacy |

Native `cross/Pet.cs` substitutes Modern blink at idle frames 24–31
and Classic blink at 9–12. The previous Satou implementation displayed
`blink.png` (240px) over Modern idle (116px), and sometimes used `grin.png`.
`idle_mouth.png` and `mouth.png` are transparent *overlays*, not body sprites.

## Implementation

- New pure `CapriPoseFamily` policy keeps a strict `modern`/`classic`
  allowlist and chooses body, frame, optional blink segment, mouth overlay
  and a small Modern click/summon bob. No LLM, input text or tool event data.
- `CapriDesktopAnimations.DrawStanding()` renders from the existing
  `third_party/capri-desktop/assets/sprites` source only, with a shared
  destination/pivot for each family's body and transparent mouth overlay.
  Modern never uses `grin` or `arrive` because those are Classic assets.
- Voice transitions no longer reset the body animation frame to zero:
  a stable per-character animation epoch is maintained. When speaking,
  the body stays on the same family and the correct mouth overlay animates
  at 12FPS (phase-timed preview, **not phoneme/audio-driven lip sync**).
- Modern idle blink is substituted at frames 24–31 every second idle cycle;
  Classic at frames 9–12 every second idle cycle. Disabling Blink or using
  Static Mode disables automatic blink.
- Modern clicks and summons use gentle motion without a foreign pose.
  Classic click uses native 240px grin, Classic summon uses 240px arrive.
  Voice priority/cooldown and event toggles still apply.
- Settings > Appearance has "Preset pose Capri Desktop": Modern(default)
  and Classic, saved in the existing local ignored
  `workspace/avatar/behavior-preferences.json`. It has no effect on the
  separate CapriCore character or other custom models. Old preference JSON
  automatically receives the Modern default, while unknown/duplicate pose
  values fail closed.
- When the external assets are absent/invalid the old Satou pack fallback
  is retained; the importer and original user files remain untouched.

## Animation performance

Balanced uses the real standing FPS (24 Modern / 8 Classic). Eco continues
to cap idle at 1FPS, with a higher cap while recording/speaking, and Static
stops the animation timer. The local PNG cache holds at most three decoded
sheets at any one time. No secondary model, camera, GPU renderer or
new permissions were added.

## Scope boundaries

This stage supports **Standing only**. The 196px Perch and 372px Laydown
families are intentionally isolated pending dedicated position/anchor
metadata, per-family transitions and dock collision tests.
The 240px `walk.png` is prepared for a later bounded movement controller,
but walking is not enabled now and must not be mixed into Modern idle.

No imported licensed imagery is committed. Artwork remains under the user's
private gitignored workspace, with existing PolyForm Noncommercial and
artist credit notices. No change to Python STT/TTS, memory or tool permissions.

## Windows testing

Stop the currently running desktop before building, then run:

    git pull origin feature/s8-3-supertonic-local-backend
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python main.py --voice --avatar

Expected **171** desktop smoke checks (16 new); Windows render smoke still
runs 54 dock cases plus the already-imported CapriCore set and also tests
**both** original Capri Desktop standing families with native blink,
mouth overlay, processing and click rendering.

Manually select Capri Desktop; under Appearance switch between Modern and
Classic. In Modern, click/F9/voice/idle blink should not abruptly change
body profile. In Classic, grin/arrive should match the classic idle stance.
Switch to CapriCore and confirm its independent artwork is unaffected.
Verify Eco/Static, closing/reopening chat, summon and restart persistence.

The authoring environment cannot run WinForms or .NET; no successful local
Windows build is claimed. Actual user-side render tests and a screenshot
are required before enabling advanced roaming or Perch/Laydown poses.
