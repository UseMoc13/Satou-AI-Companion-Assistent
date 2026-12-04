# Avatar V7.8 — Capri Rift (procedural center-out teleport FX)

Base: owner-approved V7.6 behavior restored in
`feature/s13-avatar-v7-7-5-native-teleport-only` (commit `0935f92`).

Branch: `feature/s13-avatar-v7-8-capri-rift-procedural-teleport`.

## User request / reference

The owner supplied a **preview screenshot only** of successive
`006.png`–`019.png` artist frames. The visible visual language:
dark/transparent empty space, sharp **neon magenta-red diagonal
slashes**, selective thin **bright green** streaks, and a small
late-stage center starburst. The owner explicitly specified that
**no new image/spritesheet should be generated**.

The existing `capri-glitch` FX already draws dense broad ribbons along
the route from avatar to dock. This was not the requested effect:
the new style must **originate from a center point, expand outward,
and stay sparse**, avoiding busy particles or broad path-filling
polygons.

## Implementation

A new opt-in saved FX style `capri-rift`, labeled in
Settings → Capri Pose / Dock Teleport as
**"Capri Rift · sayatan neon keluar dari titik tengah"**.
The general visual-model teleport settings also expose the style.

`CapriRiftFx.cs` draws GDI+ geometry directly, without any PNG,
image-generation output, shader, DLL, new UI window, tool calls,
network access or additional permissions. Four or five tapered
magenta slashes grow from a localized center through fourteen
deterministic frame steps. A single transient green diagonal and a
compact center-star fracture appear briefly near the peak; a few
fine cuts are visible earlier. Fade-out leaves the overlay transparent.

Two *localized* bursts are drawn on the pre-existing
`DockTransitOverlay` animated timeline:
- departure: at `from`, during approximately 0%–64% progress,
- arrival: at `to`, during approximately 36%–100% progress.

This supports summon, hide, left/right recall and scene teleport.
There is no giant ribbon across the entire avatar-to-dock corridor.
The overlay stays per-pixel ARGB, click-through and
no-activate, as it was in V7.6. The radial style requests a bounded
170px margin in `DockTransitPolicy.OverlayPadding`; the existing
6-million-pixel surface cap and safe fallback still apply.

Existing preferences for speed, intensity, line width, custom color
overrides and effect scope are preserved. Default Capri style
remains **`electric`**; V7.6 `capri-glitch` and other FX remain
unchanged until the owner explicitly selects the new style.

The user previously canceled `form.png` and `disapires.png`.
Neither file is loaded, drawn, created or deleted by V7.8.
`heart` and `chair` directories are also untouched.

## Owner Windows acceptance

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-8-capri-rift-procedural-teleport

dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

In Capri settings, choose the new **Capri Rift** teleport effect.
Start with Normal speed, Medium intensity, and automatic primary /
secondary colors. Adjust the existing speed and intensity controls
only after checking the original default.

Checklist:
- [ ] Summon: magenta slashes emerge around the center of the target
      avatar, with a brief green accent, then clear
- [ ] Recall/hide: slash fragments expand from the avatar and disappear;
      no unexpected giant ribbon spanning the desktop
- [ ] Random/scene teleport: burst at source, then another localized
      burst at destination; final pose and seat anchor stay correct
- [ ] Only a few clean slashes, not a dense dust cloud; the desktop
      remains transparent between/around the fragments
- [ ] Other `electric`, `capri-glitch`, `glitch`, `fade`, and
      `off` choices still work exactly as before
- [ ] No dependency on `form.png` or `disapires.png`
- [ ] Multi-monitor/topmost, gravity, taskbar/dock seat, native
      blink/glitch/shadow/facing and voice do not regress

Smoke test compiles `DockTransitFx` and `CapriRiftFx` into the
WinForms desktop smoke harness and checks style validation, persisted
preferences, 14-frame growth, intensity/radius bounds, overlay
padding and drawing sparse, colorful, truly transparent pixels near
the source/destination rather than a full-screen fill.

**Runtime limitation:** No Windows .NET build/GUI acceptance has
been performed by the assistant. Owner must run the checks before
marking V7.8 complete.
