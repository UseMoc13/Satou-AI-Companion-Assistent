# Avatar V7.5 — persistent idle-glitch shadow + taskbar/dock facing controls

Base: V7.4 commit `e0e5269c79f7d8639595e002bd4aaeb5533b953c`.
Branch: `feature/s13-avatar-v7-5-idle-glitch-shadow-surface-facing`.

## Owner request (2026-11-25)

V7.4 behavior is visually "sudah bagus". Two targeted improvements:
1. When floating Modern idle changes temporarily into `idle_blink_glitch`,
   **retain the already configured shadow/aura** rather than hiding it.
2. Permit independently choosing **direction of seated perch on Windows
   taskbar and Satou dock**, without overriding window-specific V7.3
   left/right positioning and facing or changing the native flipped art.

## Implementation

### Shadow continuity while micro glitch is active
The previous `AvatarForm.OnPaint` required
`microGlitchStartedAt < 0` in `modernShadow`; the shadow draw also lived
in the *fallback standing art* branch, after the glitch renderer had
already reported `painted=true`. Both paths hid shadow until glitch
completed (~670 ms).

The new `CapriShadowStyle.ShowModernIdle` policy keeps the V6/V7 floating
Modern idle requirements (physics-active, floating, idle pose, idle voice,
not dragging/walking/teleporting), but **does not depend on micro-glitch
start, clip name or duration**. The configured shadow layers are painted
**before** the foreground idle, native `idle_blink_glitch` or flipped
variant. The shadow stays behind the visual glitch; frame choice,
colors, opacity, X/Y profiles, bob/trail, and timing continue using
the original V6 implementation. Seated, moving, falling and drag
states still have no Modern idle shadow, as before.

### Separate taskbar and dock seated-facing modes
New optional `BehaviorPreferences` fields:
- `CapriPerchTaskbarFacingMode`: 0 use general, 1 left, 2 right
- `CapriPerchDockFacingMode`: 0 use general, 1 left, 2 right

Default 0 preserves **older saved settings** and their general
`CapriPerchFacingMode`. Load allowlist, strict int validation, bounded
modes, JSON save and reset are wired.

Settings → Capri Pose:
- DUDUK · TASKBAR: **Arah duduk di taskbar**
- DUDUK · DOCK: **Arah duduk di dock**
- DUDUK · JENDELA: original general facing setting remains as **Arah
  duduk umum**, with its existing window edge control unchanged.

Each control offers "Ikuti arah duduk umum", "Selalu hadap kiri" and
"Selalu hadap kanan". Choice updates use the existing immediate
`ApplyBehaviorPreferences` mechanism; if Capri is currently perched on
that surface, visual facing changes in place without modifying location
or seat anchor.

Both gravity-based dock and taskbar landings pass their actual support
type to `SetScenePose`. The dock flag now travels into `SetScenePose`
rather than being set immediately afterward, so the facing override is
resolved correctly at the moment the new perch is rendered. Falling
to floor / taskbar and held-drop taskbar already pass `onTaskbar`.
Left-facing `perch_flipped`, blink, talk and glitch continue to use the
native V7.4 asset selection and GDI mirror; the new controls only change
`lastFacingDirection`.

No changes to dock-window following, minimize detection, V6 floating lock,
glitch probability, AI routing, voice, tools or memory.

## Required owner-side Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-5-idle-glitch-shadow-surface-facing
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Enable Capri Modern floating idle shadows with visible opacity/layers
   and high idle-glitch chance. Watch several `idle_blink_glitch` cycles:
   shadow stays present **throughout** the glitch, behind it, with the same
   color, offset and opacity. Verify the shadow is still absent from perch,
   falling, walking and manual dragging as expected.
2. Settings → Capri Pose → DUDUK · TASKBAR: choose Left, seat Capri on
   Windows taskbar via physics/normal drop, verify actual
   `perch_flipped`+blink and position stability. Change to Right **while
   still seated**, then to "Ikuti arah duduk umum" and verify immediate
   updates and no movement.
3. Seat Capri on the Satou dock. DUDUK · DOCK: choose Right, then Left
   while seated. Verify `perch.png` / `perch_flipped.png`, blink and
   glitch match selected direction, and dock can still move while the
   pose and heading stay attached. Set global direction opposite to the
   dock's explicit override: dock override must win.
4. Test app-window seating left/right and minimize: original V7.3
   window controls must take priority and not use taskbar/dock overrides.
   Test floating lock, native idle-glitch baseline, shadow settings and
   V7.4 dock attachment as regression checks.
5. Restart application to verify independent taskbar/dock selections
   persist. Press **Reset pose** and verify both return to the general
   direction fallback.

## Evidence and limitations

Added C# smoke assertions for surface-override precedence, native blink,
shadow eligibility, safe enum ranges, JSON persistence and backward
compatibility. **No Windows WinForms build, smoke or live visual acceptance
was run by this assistant.** Do not claim new checks passed until owner
supplies results. Untracked local files are outside the changeset.
