# S11-D3C4 — Compact Capri Poses, Nearest Window, Drag Facing and Topmost

## Baseline

The user's Windows D3C3 log confirms **328 portable smoke checks passed**, a successful clean `.NET 10-windows` build, and normal Python voice startup. D3C4 builds from `feature/s11-d3c3-still-pose-teleport`; no Python voice, desktop tool, camera or AI permissions are added.

## Changes

- **Emote menu**: only two restrictions are presented as toggles (shown with ☐ / ☑ text): **Diam · jangan berjalan** and **Diam · jangan teleport**. Every other entry is a plain action, with no universal check-mark gutter. Restrictions are session-local and independently toggleable. Manual up/down/horizontal movement and random walks obey the walking restriction; manual/ambient teleport obey the teleport restriction; direct emote poses, voice and recall remain accessible.
- **Pose actions**: four explicit location choices: **Duduk di taskbar**, **Duduk di atas jendela terdekat**, **Berbaring di taskbar**, **Berbaring di atas jendela terdekat**. Target windows are enumerated for geometry only (no titles, screenshots or activation), and chosen by squared distance from the avatar's present location. Hidden/minimized/self-owned/too-small/offscreen candidates fail closed. Taskbar targets prefer the avatar's horizontal position and sit approximately 14 px lower than the previous placement.
- **Smaller pose art**: source PNGs are unchanged. Capri perch, talk and matching glitch are painted at 70% of standing scale; laydown at 55%; sleep/wake at 67%; optional dangle at 72%. Taskbar poses have an additional small downward render offset. The actual transparent form bounds stay unchanged, preserving scroll/drag and hit targeting.
- **Drag**: the avatar's direction follows the most recent *horizontal mouse displacement*. Drag left→right faces right; drag right→left faces left (4-px hysteresis), even within the same drag. Pure up/down movement retains the last-facing direction. Ordinary repositioning retains the current seated/lying pose and doesn't restart it as idle or dangle. An actual drag detaches the old app-window anchor; window-following is paused during drag. When a proposed drag crosses monitor safety margins, Capri may show `dangle.png`, fall back if it's missing, and return to idle after a short optional dangle pose on release. Positions are clamped to the pointer's actual monitor, including negative coordinates.
- **Manual and ambient turns**: the emote menu has **Hadap kiri** and **Hadap kanan**. Random Events has opt-in **Random turn kiri/kanan** with a 10–360 second interval, independent of random walking. It changes only the visual facing, with no movement or teleport.
- **Vertical motion**: up/down is rendered with the last matching *standing* pose; Classic ground-walk animation and horizontal settle are never played when the walk controller's vertical flag is set. The accepted direction remains after the move ends.
- **Topmost recovery**: on visible/activation events and at a throttled ~1800ms cadence while displayed, a nonactivating `SetWindowPos(HWND_TOPMOST, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_NOSENDCHANGING)` reasserts topmost **only when the user's original Always On Top setting is enabled**. No focus/resize is taken from other apps; FX overlay phases are excluded and topmost is repaired after random teleport. Exclusive fullscreen or another topmost application can still affect ordering.
- **Recall FX**: manual and random-position teleport continue to inherit the configured recall style, colors and speed as in D3C3, without a separate slow 1.7-second timeline. Automatic random events continue to skip arrival art. 
- **Tests**: add portable checks for drag-facing hysteresis, negative-coordinate edges/dangle, nearest-window ranking, compact pose scale, ledge center selection, and validated random turn settings/clock. No sprite PNG is copied into the Satou repository.

## Source and rights

Capri source: https://github.com/lachydotmcg/capri-desktop (PolyForm Noncommercial License 1.0.0, required notice Copyright 2026 Lachy). User-provided original sprite sheets remain local; the patch uses bounded WinForms geometry and does not redistribute art. Original dangle clip is optional and only used when a validated local sheet can load.

## Windows acceptance

```powershell
git fetch origin
git switch --track origin/feature/s11-d3c4-scene-drag-facing
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
dotnet build apps/satou-desktop/Satou.Desktop.csproj
python main.py --voice --avatar
```

1. Open emote by holding right mouse on avatar or recall. Confirm the **two toggle icons only**, and that ordinary actions do not show checkmarks. Toggle walking OFF while leaving teleport ON, then reverse; check separation.
2. Set a non-maximized app window near the avatar and another farther away. Choose **Duduk** or **Berbaring di atas jendela** and verify the *nearer* eligible window is chosen; move the chosen window and confirm the avatar follows until manually dragged or the window disappears.
3. Try **Duduk di taskbar** and **Berbaring di taskbar**: verify the avatar is smaller, anchored near its current X, and drawn lower without clipping. Test each on an additional monitor with negative coordinates.
4. While Capri is sitting/lying, drag **right, left, right again**, stopping briefly between reversals: facing must reverse with the drag without returning to idle. Drag strictly up/down: facing must remain unchanged. Drag beyond a monitor boundary and verify optional dangle appears and the actor stays on-screen.
5. Click **Hadap kiri** and **Hadap kanan** from emote; test manual Naik/Turun from both orientations (no sideways walk sprite during vertical movement). Enable **Random turn** and verify it never moves the avatar.
6. Enable Always On Top. Switch between windows, minimize and restore, move avatar, and teleport using the configured recall electric/glitch FX. It should remain visible when supported by OS z-order. Turn off Always On Top and verify the app does not force itself on top.
7. Test Manual Teleport and Ambient Teleport after selecting Fast, Normal, Dramatic and Custom recall FX. Random event must skip `arrive.png`, and effect style/colors should match recall.
8. Verify prior Sleep/Perch/Lay duration preferences, frequent seated glitches, voice F7/F8/F9, text chat, model switch, dock and recall controls.

## Limitations

D3C4 does not introduce full physical collision, occlusion-aware ledge stacking, or always-win exclusive-fullscreen z-order. Drag outside the screen is clamped to prevent losing the avatar; the original Capri `dangle.png` sheet is optional. Native Windows compile and visual acceptance are **not yet verified** until the user runs this branch.
