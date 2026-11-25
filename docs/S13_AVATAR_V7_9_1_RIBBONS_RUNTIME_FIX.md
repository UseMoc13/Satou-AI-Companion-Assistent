# Avatar V7.9.1 — Capri Ribbons runtime visibility

## Evidence
User Windows build succeeded and desktop smoke reported 500 checks and 0 failures,
but a 9-second recording showed Capri relocating without visible energy ribbons.

## Root cause
AvatarForm.StartTransitOverlay() used a manual style allowlist missing
capri-ribbons, even though DockTransitFx could paint this style.
Scene teleport also unnecessarily required a dock to create its overlay.
Furthermore the legacy native leave/arrive frames could own the avatar for
the whole short transit duration, masking the desired gather/reform.

## Fixes
- Allow capri-ribbons in the actual summon/recall/hide overlay start path.
- Permit Capri scene teleport overlay independent of dock presence.
- When the selected style is ribbons, use the procedural body visibility
  timeline: fade out during gather, hide during travel, fade back during reform.
- Skip the legacy native leave animation for ribbons only.
- Default normal ribbon duration is at least 720ms; fast at least 280ms.
  Explicit custom durations override the new minimum.
- Existing electric, glitch, fade, capri-glitch and other behavior preserved.
- Smoke checks for timing and unchanged existing FX behavior.

## Run on Windows
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-1-ribbons-runtime-fix
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri

Select Settings > Capri Pose > Capri Ribbons. Ensure Transit scope includes
Recall, use Preview teleport, and verify visible ribbons between two locations.
Also test dock summon/hide, topmost, and non-Capri visual modes.

No Windows .NET compiler or desktop compositor is available in the authoring
environment, so GUI acceptance must be completed by the owner.
