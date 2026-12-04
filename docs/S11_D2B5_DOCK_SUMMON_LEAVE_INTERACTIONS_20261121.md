# S11-D2B5 — Capri Desktop Summon / Leave / Dock Interaction Refinement

## Windows baseline

User-confirmed S11-D2B4: 191 desktop smoke checks passed, the .NET 10
WinForms desktop built, 54 dock render checks passed, both Capri standing
families rendered with synchronized mouth/Classic crossfades, all 18 Python
typed-chat tests passed, and Supertonic voice playback worked.

## Scope

This patch improves **dock hide and summon**. It does not activate roaming,
perch/laydown art, tool permissions or new AI behavior.

Original Capri Desktop source (`cross/Pet.cs`) defines `leave` as 12 native
240×384 frames at 15FPS. The modern standing family has a different
116×384 profile and no same-family leave sequence; mixing them previously
caused an abrupt change in body width/angle.

### Implementation

- New deterministic `CapriDockTransition` state, owned by AvatarForm's
  existing GUI timer. Classic: `leave.png` 12 frames / 800 ms in Balanced,
  1,000 ms in Eco. Modern: 360 ms same-body alpha fade in Balanced and
  600 ms in Eco. The latter never borrows Classic artwork.
- `CapriDesktopAnimations` loads the native Classic leave strip with the
  original geometry (12×240×384). Native image size and linked paths are
  validated by the existing PNG loader. If the source is missing/corrupt,
  dismissing falls back to immediate Hide without crashing.
- Modern's fade is applied via WinForms **Form.Opacity** (not half-alpha
  bitmaps on a TransparencyKey canvas, which would create dark silhouettes).
  Opacity is restored after cancel/hide; only the avatar window is affected,
  never the dock.
- The dock summon button is reversible: click Hide, then click again before
  the transition finishes → cancel the exit and recall the visible avatar.
  No artificial movement between screens or offscreen coordinate changes.
- Dragging the avatar, editing dock settings, switching visual models, or
  receiving a new non-idle voice.phase cancels a pending hide. Transition
  actions do not interrupt voice or steal keyboard focus.
- Active voice, Static Mode, disabled animation, or other visual models
  retain immediate Hide. The `recall-hide` dock mode still recalls an
  avatar dragged away from home before allowing Hide.
- Avatar visibility updates on completion, not mid-transition. The same
  dock stays visible and usable. The standard WinForms timer stops when
  the avatar is hidden; no new timers or threads are introduced.

### User-facing setting

Settings → Appearance → **Animasi sembunyikan ke dock**, default ON.
Turning it OFF chooses immediate Hide for subsequent dismissals; turning
it off while a transition is underway finishes hiding safely. Stored as
one visual-only boolean `AnimateDockExit` alongside the existing pose
and lip preferences. Prior JSON files migrate to enabled, invalid string
and duplicate fields fail closed.

### Safety and resource constraints

- No third-party PNGs are committed; previously imported local art remains
  under ignored `workspace/avatar/packs/capri-desktop/third_party`.
- No extra audio, TTS processing, STT, LLM calls, tool permissions,
  screenshot/screen analysis, or persistent user conversation data.
- Eco uses the existing capped GUI timer cadence and a longer transition,
  avoiding a busy loop or high CPU use. Static always hides immediately.
- All timeline calculations use bounded durations and frame indices; a
  second press or voice event cancels the visual transition.

### Tests on Windows

Stop Satou, then run:

    git pull origin feature/s8-3-supertonic-local-backend
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-dock-render-smoke/Satou.Dock.Render.Smoke.csproj
    python -m unittest tests.test_gui_text_chat_s11c -v
    python main.py --voice --avatar

Expected: **212 desktop smoke checks** (21 new), 54 dock cases and optional
imported CapriCore + Capri Desktop render suites, now also testing native
Classic leave frames 0/5/11 and Modern fade alpha at 100/50/5%.

Manual checks:

1. Select Capri Desktop Classic, dismiss from dock, watch native leave, click
   summon again and verify the original standing sprite returns.
2. Select Modern and dismiss: narrow body fades, never swaps to Classic.
3. Click dismiss, then click again *before* animation finishes. Avatar stays.
4. Change dock orientation, move dock, use a secondary monitor, confirm
   avatar remains in bounds and recall still works.
5. Change between Balanced/Eco/Static; disabled toggle and Static should
   hide immediately, and setting persists on restart.
6. Begin F9 voice during an exit: UI cancels pending hide; voice remains
   usable, lip/speaking works and ESC returns idle.
7. Switch to CapriCore/original Satou; Hide remains immediate and artwork
   does not mix between characters.
8. Repeat with dock `recall-hide` and `toggle`, including a freely
   dragged avatar, and exit without hanging background processes.

This environment cannot run Windows .NET; successful compilation and visual
testing must be confirmed locally on Windows. Only source analysis and
GitHub commit integrity can be verified from the authoring environment.
