# S15-C5.3 — Capri speech bubble: Windows build and smoke regression fix

Base: `feature/s15-c5-2-bubble-side-fallback`.

## Owner report — 25 November 2026

- `dotnet build apps/satou-desktop/Satou.Desktop.csproj` failed with six C# parse errors in `CapriAnswerBox.cs` lines 118–120. Root cause: a duplicated `maxWidth/minHeight/maxHeight` argument block following the `CapriAnswerBubblePolicy.Measure` call.
- `dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj` failed the C5.1 bubble placement assertion in `Program.cs` line 305. Root cause: the test expected ABOVE when a user-requested BELOW placement was blocked by the taskbar; C5.2 instead prioritizes a full-fitting left/right bubble before the alternate vertical side.
- Voice/avatar CLI reached the F9 ready state; its printed `gemma3:4b` local-model label is a separate settings/runtime issue and does not certify Groq activation.

## Changes

1. Remove the three duplicated named arguments; preserve the original bubble geometry and text measurement.
2. Adapt the stale C5.1 smoke expectation to C5.2's side fallback. Assert preferred BELOW when available, a LEFT bubble near the taskbar when blocked, the required 16px gap, on-screen bounds, and a RIGHT-pointing speech tail.
3. No changes to rendering, avatar motion, TTS/STT, cloud privacy, tool permissions, transcript history, or saved chat settings.

## Acceptance

Only source review and GitHub diff verification were completed in this environment. Windows .NET build, desktop smoke and visual acceptance **remain pending**.

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s15-c5-3-bubble-build-smoke-fix
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Visually confirm bubble above first; side fallback left/right at the top edge; valid horizontal tails; no hover/Quick Input collisions; and custom font, dimensions, gap, opacity and BELOW preference. Do not mark as accepted until the owner provides Windows outputs.
