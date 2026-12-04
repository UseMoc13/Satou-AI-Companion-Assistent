# S11-D3C1 — Capri Emote Events, Vertical Motion, Safe Perches

## Source review and rights

Adaptation is based on the public original **Capri Desktop** source: https://github.com/lachydotmcg/capri-desktop . Required Notice: Copyright 2026 Lachy (https://github.com/lachydotmcg). Capri code, art and animations are attributed to the Capri project and its artist. Original material is governed by **PolyForm Noncommercial License 1.0.0** (see https://github.com/lachydotmcg/capri-desktop/blob/main/LICENSE.md ); additional third-party assets may carry separate notices. This patch does not vendor/repackage any Capri PNGs.

Verified upstream architecture and authored metadata:

- `cross/Pet.cs`, `cross/Moves.cs`, `cross/Perches.cs`: perching is anchored to a ledge; follows a window's bounds; checks disappearance/occlusion; idle/voice can choose matching perch/laydown variants; wandering is a separate user-controlled feature.
- `quest/Assets/Capri/Resources/CapriSprites/clips.json`: `perch` 60 frames at 30 FPS in 20×3 cells of 196×384; `perch_arrive` 14 at 15 FPS, width 288; `perch_blink` 8 at 30 FPS; `sleep` 16 at 6 FPS; `wake` 13 at 15 FPS; `dangle` 24 at 10 FPS, 17 columns × 2 rows.
- `cross/Moves.cs`: `laydown` and `laydown_talk` are authored as 60-frame 30-FPS clips. The optional runtime sheet loader derives their cell width from a validated PNG grid, as release artwork may differ from the Quest sample.

## New Satou features

1. Hold **right click for ~480ms** on the avatar or recall button to show a compact emote menu. A short right-click on the avatar still toggles chat; a short right-click on recall **immediately hides the avatar and silently returns its hidden location to dock**. Left recall retains its previous behavior.
2. Menu actions: stand/idle; perch on taskbar; perch on a visible app window with suitable headroom; lay down; sleep; wake; dance; glitch; randomly teleport; move up/down; hide. Unsupported optional local clips are disabled, not silently replaced with mismatched body art.
3. Perching uses a pure bounded `CompanionScenePolicy` and a geometry-only `CompanionWindowSurfaces` adapter. It finds visible top-level Windows window rectangles without reading their title, contents, screenshots, or pixels, never activates an application, and follows the selected window while valid. It returns home if the window becomes invalid. Taskbar perch uses screen WorkingArea/Bounds rather than guessing a taskbar HWND.
4. Vertical manual movement uses the existing speed (80–480 px/s), distance (40–400 px), easing, timer, and monitor bounds. It does not play the ground-walking legs while moving up/down. Settings > Appearance adds **Naik** and **Turun** controls; the emote menu includes them too.
5. Original Capri pose sheets are optional and loaded strictly from the user's existing local `workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites/` folder. Grid dimensions and PNG signature are validated. The renderer never mixes Capri Desktop Classic art with Modern or CapriCore.
6. Seated talking selects `perch_talk.png` or `laydown_talk.png` if present. Otherwise the corresponding seated pose remains on screen while voice speech runs; an upright talking sprite is not substituted. Sleep yields to voice. Drag/recall/model/resize and shutdown cancel scene behavior.
7. Random scenes **OFF by default**: enable under **Settings > Behavior > Event Ambient & Emote**, optionally enable random glitch teleport and window perch separately, with selectable interval 30–360 seconds. Events run only during idle with no user-open panels and no active voice, drag, transit or existing emote.
8. Capri random teleport may relocate on any connected monitor within its visible bounds, optionally landing already in perch or sleep. A bounded 680ms disappear/reappear transition uses Capri Glitch overlay where feasible; no screen-wide white flash or background permissions.

## Optional local artist assets

The implementation intentionally does not add copyrighted sprite files to Satou GitHub. You can use an existing local Capri Desktop checkout under the expected `third_party/capri-desktop` folder, or copy its `assets/sprites` directory into that checkout. Relevant optional PNG names: `perch.png`, `perch_blink.png`, `perch_talk.png`, `perch_glitch.png`, `perch_music.png`, `laydown.png`, `laydown_talk.png`, `sleep.png`, `wake.png`, `dance.png`, `glitch.png`, `dangle.png`, `perch_arrive.png`, and `perch_leave.png`. **Do not rename/mix sprite sources**. The prior required standing files remain mandatory for Capri Desktop load; optional files are validated independently.

## Windows acceptance and instructions

```powershell
git fetch origin
git switch --track origin/feature/s11-d3c1-emote-events
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

Manual checklist:

- Press avatar right-click briefly: chat should toggle. **Hold right-click (~0.5s)**: the emote menu should open instead, without opening chat.
- Press recall **left**: previous summon/hide/reposition policy. Press recall **right briefly**: avatar hidden immediately without a visible frame near its previous position. Hold recall right: menu opens instead.
- Choose Capri Desktop Classic or Modern, use **Duduk di taskbar** and **Duduk di atas jendela**. A suitable non-maximised application window with enough headroom is required for window perching. Move/close that app: avatar follows or safely returns home.
- Choose `perch`, start speaking via F9/F8 and test whether `perch_talk` remains seated; repeat `laydown` with its talk clip. Choose sleep, wake, dance, glitch. If an item is disabled, the matching optional artist sprite is missing/invalid.
- From Appearance, test Naik/Turun at 80/220/480 px/s and 40/180/400 px near top/bottom of both positive and negative-coordinate monitors. No screen crossing or stepping outside a monitor.
- With random scenes **disabled**, leave Satou running idle: it must not move by itself. Enable random scenes, set interval 30 seconds and keep chat/settings closed to observe events. Enable random teleport and random window perch separately.
- While any scene action runs, test `Stop`, drag, recall, model switch, resize, Static/Eco, voice F9/ESC and typed chat. Confirm dock FX and visual state do not leak or become stuck.
- Shut down and restart Satou. No random action is enabled unless opted in, and prior walking preferences should survive.

## Known limitations / next gate

This is an early scene engine, not a full port of upstream physics. Window positioning is best-effort by top-level rectangle and requires headroom, without occlusion-aware window stacking, titlebar hit testing, physical gravity, fall/collision simulation, or per-application accessibility integration. Full-spectrum original frame transitions are not yet staged. Auto-roam remains off and unrestricted AI-controlled movement is not introduced.

**The portable policy changes are checkable in smoke tests, but Windows build, P/Invoke behavior and visual appearance remain unverified until the owner tests this branch.**
