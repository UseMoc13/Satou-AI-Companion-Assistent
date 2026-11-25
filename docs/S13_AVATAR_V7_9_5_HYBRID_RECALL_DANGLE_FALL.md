# Avatar V7.9.5 — Hybrid recall, dock hide and faster dangle fall

Based on V7.9.4. The previous V7.9.4 branch remains unchanged.

## Hybrid recall
- Settings > Capri Pose > Posisi setelah recall/summon > Hybrid.
- Each summon/recall independently chooses Floating (50%) or Dock Perch (50%).
- The selection is made before showing the avatar or rendering the
  entrance transition; it is not rerolled every frame.
- Dock Perch falls back to Floating when dock or perch sprite is unavailable.
- Only Capri Desktop Modern with physics enabled uses recall landing modes.
- Other packs/Classic keep their prior behavior.

## Hide while perched on dock
- Summon dock control now hides Capri even when she is seated on the dock,
  including the recall-hide dock mode.
- Keep the existing perch frame while the outgoing visual effect renders.
- Release seated state only AFTER the avatar window is hidden.
- Right-click quick-recall hide also retains the perch pose until hidden.
- If animation is disabled or Static mode is selected, clean up the seat
  immediately after hiding (no stale dock anchor).

## Gravity and falling art
- Acceleration 1150 -> 2100 px/s^2, speed cap 850 -> 1450 px/s.
- Physically falling Capri Modern draws native dangle.png for the duration
  of the fall, starting animation time at the actual gravity event.
- Drag dangle, teleport ribbons, sitting, walking, lip-sync and window
  follow keep their existing rendering priority.
- Swept ledge and icon collision logic is unchanged.

## Validate on Windows

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-9-5-hybrid-recall-dangle-fall
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

1. Select Capri Pose > Recall Landing > Hybrid and summon/hide repeatedly.
   Confirm both Floating and Dock Perch occur on successive calls.
2. Recall Capri when already perched on the dock and confirm pressing the
   summon/hide control hides her (no forced second teleport).
3. Right-click recall hide while perched, then summon. Check no idle flash,
   no orphan dock anchor and correct follow-on-dock movement.
4. Drag/release Capri high above the taskbar and window: falling should
   show dangle.png and speed up; on contact switch to perch naturally.
5. Check both monitors, horizontal/vertical dock, and original settings
   Normal/Floating/Dock.
6. Verify the effect and landing modes persist after restart.

Live Windows build, smoke results and desktop animation acceptance were not
available to the authoring environment; run the above locally before merge.
