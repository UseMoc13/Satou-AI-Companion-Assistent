# Capri Desktop — Native Sprite Contract (S14)

**Source of truth:** user-provided `assets.zip` (25 Nov 2026), especially `assets/sprites/` (53 PNG files). Applies to `feature/s14-capri-asset-contract-native-sprites` and later changes. The uploaded pack is not checked into GitHub: the local runtime searches `workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites/`. This document is a contract for code review, **not** a substitute for verifying local PNG availability.

**Machine-readable mapping:** [`docs/capri_sprite_mapping.json`](capri_sprite_mapping.json) is the canonical family-to-filename / facing / frame-grid registry for future changes. Update it together with `CapriDesktopAnimations.Clips` whenever sprite mappings change. The audit script checks their consistency.

## NEVER assume the suffix means pre-mirrored pixels

Visual inspection of frame 0 for standing, perch and laydown families showed that the supplied `*_flipped.png` files generally **retain the same overall body orientation**, with different artwork details. They are not a universal `ImageOps.mirror` of the regular files. Consequently selection and visual mirroring are distinct:

- **Modern standing / floating** (`idle`, `idle_blink`, `idle_blink_glitch`): source art faces left. For `lastFacingDirection == -1`, select normal PNG and `flipHorizontal=false`; for `+1`, select native `*_flipped` when present and `flipHorizontal=true`. This MUST follow `AvatarWalkController.FlipStanding`, not `FlipPerch`.
- **Perch / laydown** (base, blink, talk, glitch, leave, arrive): source art faces right. For `lastFacingDirection == +1`, select normal PNG and `flipHorizontal=false`; for `-1`, select native `*_flipped` when available and `flipHorizontal=true`. This MUST follow `CapriPerchFacingPolicy.FlipPerch`, not `FlipStanding`.
- **Never mix selectors:** the bug seen on 25 Nov 2026 came from choosing `idle_blink_glitch_flipped` using `-1` while normal idle chose `idle_flipped` using `+1`; laydown selected flipped using `-1` but mirrored using `+1`. The source orientation differs between standing and seated/lying families.
- Pixel evidence (first frame): `idle` versus `idle_flipped` mean RGBA difference ~6.5, versus a horizontally mirrored frame ~27.0; for `laydown`, ~8.5 versus ~45.6. The native files are alternate artwork, not already-horizontally-mirrored frames.
- The same direction must drive body, blink, talk, glitch, leave and arrive. Re-resolve from the **base name each frame** so a stale `_flipped` selection cannot survive a facing change. A native variant must never be used as an independent random choice.
- Do **not** apply this rule blindly to imported packs or newly added art: first inspect frames for actual native orientation, then document the result. Do not flip the whole avatar window; only the sprite pixels.

## Known PNG inventory and dimensions

These are **full-sheet dimensions**, measured from the uploaded archive. Frame counts follow directly from native sprite grids.

| Family | Native files present | Frame grid |
|---|---|---|
| Modern standing | `idle`, `idle_flipped` | 60 × 116×384 |
| Standing blink | `idle_blink`, `idle_blink_flipped` | 8 × 116×384 |
| Standing blink glitch | `idle_blink_glitch`, `idle_blink_glitch_flipped` | 8 × 116×384 |
| Standing mouth | `idle_mouth` | 5 × 116×384 |
| Classic | `idle_legacy`, `blink`, `mouth`, `grin`, `glitch`, `leave`, `arrive` | 240×384 cells, varying counts |
| Perch | `perch`, `perch_flipped` | 60 × 196×384 |
| Perch blink | `perch_blink`, `perch_blink_flipped` | 8 × 196×384 |
| Perch blink glitch | `perch_blink_glitch`, `perch_blink_glitch_flipped` | 8 × 196×384 |
| Perch talk / music | `perch_talk`, `perch_talk_flipped`, `perch_music`, `perch_music_flipped` | 60 × 196×384 |
| Perch regular glitch | `perch_glitch`, `perch_glitch_flipped` | 10 × 288×384 |
| Perch leave | `perch_leave`, `perch_leave_flipped` | 12 × 288×384 |
| Perch arrive | `perch_arrive`, `perch_arrive_flipped` | 14 × 288×384 |
| Laydown | `laydown`, `laydown_flipped` | 60 × 372×250 |
| Laydown blink | `laydown_blink`, `laydown_blink_flipped` | 8 × 372×250 |
| Laydown blink glitch | `laydown_blink_glitch`, `laydown_blink_glitch_flipped` | 8 × 372×250 |
| Laydown talk / sleep | `laydown_talk`, `laydown_talk_flipped`, `laydown_sleep`, `laydown_sleep_flipped` | 60 × 372×250 |
| Laydown regular glitch | `laydown_glitch`, `laydown_glitch_flipped` | 10 × 440×250 |
| Laydown leave | `laydown_leave`, `laydown_leave_flipped` | 12 × 440×250 |
| Other animation | `walk`, `dangle`, `sleep`, `wake`, `dance` | Native strips, mostly 240×384 |
| Other source art | `blink_glitch`, `click`, `face`, `form` | Present in archive; not part of active clip scheduler |

Additional `assets/chair`, `assets/heart`, and `assets/other/disapires.png` are supplied but not automatically enabled as runtime clips. The user previously opted against `form.png` and `disapires.png` teleport integration. **Do not reintroduce either based on mere file presence.**

## Animation state contract

1. **Modern idle / floating**: `idle[_flipped]` is the base; blink uses `idle_blink[_flipped]`; glitch uses **only** `idle_blink_glitch[_flipped]`. Legacy `glitch.png` is not a modern idle fallback. A glitch is cosmetic: no `SetScenePose`, no gravity/seat change.
2. **Perch**: base `perch[_flipped]`; ordinary blink `perch_blink[_flipped]`; random glitch should choose between **both** `perch_glitch[_flipped]` and `perch_blink_glitch[_flipped]`. Speaking uses `perch_talk[_flipped]`. Overlay effects must return to the same seat and same facing.
3. **Laydown**: base `laydown[_flipped]`; ordinary blink `laydown_blink[_flipped]`; random glitch chooses `laydown_glitch[_flipped]` and `laydown_blink_glitch[_flipped]`. Speaking uses `laydown_talk[_flipped]`; the source also provides `laydown_sleep[_flipped]` but it must only be used by a reviewed lying-down sleep state, not substituted into generic perch sleep.
4. **Glitch schedulers**: Micro Glitch and Random Events must call the same `CapriMicroGlitchPolicy.SelectClip` selection logic. Regular and blink variants are distinct, weighted options; neither always preempts the other. The global chance gates the event; per-family sliders determine effective eligibility and relative preference. If a specific sprite cannot be loaded, fall back **within the same pose**; do not switch to upright glitch art.
5. **Random facing turn**: allowed only in idle **floating lock** (not landed, falling, dragging, perched, lying, walking or teleporting). On turn, refresh all the associated base/blink/glitch variant choices.
6. **Surface teleport**: capture departure pose, old facing and surface anchor before clearing it; `perch_leave[_flipped]` or `laydown_leave[_flipped]` -> selected procedural Recall FX -> `perch_arrive[_flipped]` when destination perch, or `laydown_glitch[_flipped]` as a reform accent when destination laydown (there is no native `laydown_arrive`). Target-facing is chosen independently after teleport. Do not render idle above the native leave/arrive.
7. **Dock recall/hide**: preserve existing Capri Ribbons and dock semantics. Native perch/laydown leave/arrive is an additional pose-specific animation, not a replacement FX.
8. **Pivot / silhouette**: Perch basic sheets are 196px wide but perch glitch/leave/arrive are 288px. Laydown basic sheets are 372px wide while laydown glitch/leave are 440px. Align against **the same body/surface anchor**; changing sheet width must not move the avatar window or reverse direction.
9. **Duration and FPS**: 8-frame 12fps glitches last about 667 ms; 10-frame 15fps glitches also last about 667 ms. Normal blink frames need a real animation cadence. Validate Eco/Balanced, fast and dramatic teleport timing. Never use a fixed hardcoded sprite frame count for a different file family.

## Interaction + render priority invariants (25 Nov 2026 regression)

- `OnMouseDown` may suspend gravity, but an unchanged click/capture-release MUST restore its pre-press floating, falling or landed state. Specifically, a floating idle remains floating and retains its permanent shadow after a quick click. Use `CapriGravityMotion.RestoreAfterStationaryPress`; do not infer floating merely from the idle sprite.
- A seated or lying clip that is missing or out of frames must fall back to its own native `perch`/`laydown` family, never to standing `idle`. This applies to transient seated glitch, wake, dance, and blink as well as normal perch/laydown.
- Nonlooping `perch_blink` / `laydown_blink` have 8 frames at 30 FPS (267ms); the scheduler's 260ms hold must not outlive available art. Cosmetic 8-frame 12 FPS glitch and 10-frame 15 FPS glitch each last about 667ms and must not alter physics.
- Random floating turn MUST not run while a glitch or blink is playing, because switching direction in the middle of a strip looks like a corrupt frame.
- The smoke executable compiles pure policies, not `CapriDesktopAnimations.cs`: tests must not reference `CapriDesktopAnimations.Clips` unless that renderer is explicitly linked. Use the Python asset-audit script for source/registry validation.

## Guardrails for every later avatar PR

- Update this contract when a sprite is added, removed, renamed, or remapped.
- Check the local asset directory against `CapriDesktopAnimations.Clips`. Missing optional images should not disable the entire avatar; baseline required art remains unchanged.
- No unreviewed inclusion of `form.png`, `disapires.png`, legacy `glitch.png` for Modern idle, or generic upright art while seated/lying.
- Run `python scripts/audit_capri_sprite_contract.py --zip assets.zip` or pass `--sprites <folder>` to verify native grids and registry names.
- Verify left/right and all normal/blink/glitch/speaking/leave/arrive transitions for **each** pose before merging.
- Verify ordinary perch glitch and blink glitch both actually appear across many random ticks (set both chances >0 and use randomized seed), and that neither changes the active surface.
- Verify that a random turn fires **only** when floating. Verify no mirrored/sudden-facing change during glitch and no silhouette jump due to the larger event sprite.
- Run `dotnet build apps/satou-desktop/Satou.Desktop.csproj`, the desktop smoke project, and a visual run on the user's Windows machine.

**Status:** source archive inspected; native PNG measurements verified. GitHub stores code, not these PNG files. Live Windows rendering, build, and appearance validation still need execution on the owner's machine.
