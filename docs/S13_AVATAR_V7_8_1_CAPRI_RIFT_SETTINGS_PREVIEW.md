# Avatar V7.8.1 — Capri Rift settings location, routing and preview fix

Base: `feature/s13-avatar-v7-8-capri-rift-procedural-teleport` at commit
`d5dfb50b85904d251f58a96ea281de4e330b8887`.

## Owner feedback

The owner could **not find Capri Rift in Settings → Capri Pose**. A
similar-looking choice appeared under **Appearance**, but selecting it
did **not change Capri**.

Verified from V7.8 source:
- The first Capri FX selector was actually in the **Capri** page
  (`BuildCapri`), not **Capri Pose** (`BuildPoseCalibration`).
- The Appearance selector was explicitly **"Efek model visual lain"**
  and wrote `TransitOtherStyle`. Capri Desktop reads
  `TransitCapriStyle`; hence the other-pack selector could not
  affect Capri's summon, recall or scene teleport.
- Changing a teleport effect does not automatically play an
  animation on a standing idle Capri: it takes effect when a new
  teleport event begins.

## Fix

- A reusable **Capri Desktop** effect dropdown now appears on
  **Settings → Capri Pose**, near the top, below a dedicated
  `CAPRI · TELEPORT & RECALL FX` heading.
- The same Capri-only selector is also available under **Capri**
  and under **Appearance**, with clear labels.
- All three Capri selectors are bound to **`TransitCapriStyle`**.
  They synchronize on updates and when switching Settings pages.
- Appearance's separate `TransitOtherStyle` selector remains
  supported, but is now clearly labeled
  **"Efek model selain Capri Desktop"**.
- A pure `DockTransitPolicy.WithStyle` function explicitly routes
  preferences by pack ID. Smoke tests assert that updating Capri
  does not change Other and vice versa; invalid styles are ignored.
- All three Capri sections have a **"Uji efek (teleport acak)"**
  button. This calls the *existing* `PreviewCalibrationPose("teleport")`
  pathway, which runs the actual Capri scene teleport with the
  currently saved recall FX. It **moves Capri to a random destination**;
  it does not pretend to be an in-place preview.
- When preview is blocked by Static mode, active speaking/processing,
  the 'Jangan Teleport' lock, an ongoing transit or a scope where
  Recall is excluded, `AvatarForm` now displays an explanatory
  hint instead of silently doing nothing.

No changes to the visual shape of `CapriRiftFx`, normal physics,
window/dock/taskbar seating, voice/LLM, or tool permissions.
Canceled external `form.png` and `disapires.png` files are not
used, loaded, generated or deleted.

## Windows test

```powershell
git status --short --branch
git fetch origin
git switch --track origin/feature/s13-avatar-v7-8-1-capri-rift-settings-preview
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

Open Settings → **Capri Pose**:
1. At the top, choose **Efek teleport Capri Desktop → Capri Rift**.
2. Check that the value also appears selected in **Capri** and the
   Capri-specific selector in **Appearance**.
3. Under Appearance → **Berlaku untuk**, select
   **Semua · summon, hide dan recall**.
4. Ensure motion is not Static, voice is idle, and 'Diam · jangan
   teleport' is OFF.
5. Click **Uji efek (teleport acak)**. Capri should move to a random
   destination using the same procedural Rift as a normal recall
   (departure and arrival centers). Move the Settings window aside
   if it covers the avatar.
6. Then use the dock summon/recall/hide controls and verify the
   same selected FX is used. Selecting **Electric** should also
   revert the effect.
7. Change **Efek model selain Capri Desktop** and check that Capri's
   selected effect does **not** change.
8. Verify previous V7.6 shadow, glitch, docking, facing, window
   following and native animation features still work.

Source and smoke assertions added; **Windows build, smoke execution,
and visual acceptance have not been run by the assistant**.
