# Avatar V6 — Layered Floating Shadow, Actual Occlusion, Visible Surfaces

**Base branch:** `feature/s13-avatar-v5-floating-shadow-surface-reliability`

**State:** Source updated and static assertions added. **The V6 build and Windows visual acceptance have not been run**. Owner-reported V5 baseline: desktop build succeeded and 462/462 compact smoke checks passed; manual observations found shadow and occlusion failures. V5 tests are not V6 validation.

## Changes by owner checklist

- [ ] **A. Shadow only idle floating:** V6 explicitly limits it to Modern Capri in `capriGravity.Floating && scenePose == idle && !dragging && !walk.Active && voicePhase == idle`. No shadow during falling, standing-on-a-surface, perching, held-drag/dangle, walking, speech, or teleport.
- [ ] **B. Real independent customization:** Settings → Capri → **SHADOW PER LAYER** shows 1–4 shadow layer panels. Every layer has its own color picker, opacity 0–100%, X -100..100, and Y -100..100. Offsets remain screen-space even when Capri faces the opposite direction; only the animated bobbing phase is delayed. Added `CapriShadowLayerSettings[]? CapriShadowProfiles` validated/persisted locally; V5 global settings are read as legacy fallback when no profile has been configured. Both ColorMatrix tint/opacity and native frame mask remain in use.
- [ ] **C. Fullscreen desktop visibility:** Explorer file icons are not considered landing surfaces when covered by the fullscreen/maximized foreground or an app window above the desktop. Geometry only, no filename/content read.
- [ ] **D. Window occlusion:** Newly covered is now strictly a transition from **not meaningfully covered** to **meaningfully covered** (at least about 18% of Capri's visible body); focus changes, opening/closing nearby windows or pre-existing overlap do not independently trigger floating. When truly covered, existing floating lock + always-on-top transition is preserved.
- [ ] **E. Fine seat alignment:** Visible body X anchor is clamped inside narrow window/icon ledges. Gravity landing and follow for windows use the same seated native pivot. Settings → Capri Pose Calibration has new file/icon-specific X/Y adjustments; existing independent window perch X/Y calibration remains. Taskbar/dock code and drag `dangle` untouched.
- [ ] **F. Regression & terminal:** Smoke extends coverage for shadow profile persistence, independent directions, invalid settings, occlusion threshold, stable focus changes and narrow ledge alignment. The desktop smoke summary still prints only one PASS line (verbose optional).

The unchecked boxes mean **owner Windows acceptance pending**, not missing code. Use owner test results to check individually.

## Windows test — concise

Run in project root (do not delete untracked workspace files):

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v6-layered-shadow-occlusion-seating
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Optionally run full Python integration (no Python code changed): `python -m scripts.run_h21_validation --mode full --deep`.

When smoke passes it prints `PASS: [AVATAR SMOKE] checks=N | failures=0 ...`; N is computed dynamically, not predeclared. For details run `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -- --verbose`.

### Visual checklist

- [ ] **Shadow only floating idle.** Force float by three upper-screen releases; while floating, set layer 1 to red 95% X=-45 Y=-20; layer 2 to cyan 25% X=+45 Y=+25. Both layers must have independent directions and visibly different tints/opacity; count 1 then 4, reset, and restart to test persistence. Drag Capri or seat her on taskbar: all shadows vanish until floating idle resumes.
- [ ] **Fullscreen.** Maximize an application over desktop files; release Capri above an icon that is now hidden. It must not perch on that icon. Restore the app, then visible icon perching should remain available.
- [ ] **Meaningful occlusion.** Capri sitting on taskbar: open a window elsewhere and close it—pose stays seated. Move a normal window to actually cover at least part of Capri's body—switch to idle-floating, above windows, and stay floating. The floating lock should not restart gravity when the window closes.
- [ ] **Seat calibration.** Test file icon and restored app window. Adjust "Offset X/Y ikon" separately from existing "Duduk · Jendela" offsets; confirm position no longer overshoots and Capri follows a moved supporting window.
- [ ] **No regressions.** Confirm taskbar/dock landings, native `dangle` sprite when dragged, and random pose/events paused by default.

**Limitations:** Explorer icon coordinates and Windows z-order are OS-specific. Without a real Windows 11 visual acceptance run, no claim of finished fullscreen/icon/window behavior is justified. Avoid merging to main until approved. No new SFX/audio or AI/model/memory changes.
