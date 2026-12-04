# Avatar V7 — Follow Window, Topmost, Folder Seating, Facing and Micro-Glitch

Branch: `feature/s13-avatar-v7-window-follow-facing-glitch` (based on owner-accepted V6).
Status: source implementation committed; Windows .NET build, smoke and owner visual testing **pending**.

## Owner baseline

The V6 acceptance checklist was completed **8/8** by the owner:
shadow only on idle floating, custom 1–4 layer settings, fullscreen guards,
actual window occlusion, independent file/window calibration, and taskbar/dock/
window/icon landing all passed their manual checks. Do **not** regress these.

## V7 implementation

1. **Window-attached physics seat:** `RememberWindowAnchor` now retains the actual horizontal seat center in the supporting HWND's own coordinate system. `TryFollowPerchAnchor` recomputes the avatar's screen position from that same anchor when the window moves, rather than picking a new fractional seat every update. Support moves are checked about every 120ms. Transient missing bounds are still debounced, and only real coverage triggers floating.
2. **Persistent foreground:** Capri Desktop is always in the topmost window band regardless of requestedTopmost. Nonactivating z-order refresh has been shortened from 1800ms to 330ms; clicking the Satou dock explicitly brings Capri back above it. Other characters retain their preference policy. Fullscreen system windows may still have OS-managed z-order privileges beyond the application.
3. **Folder support:** desktop folder icons are included by the same geometry path as files/shortcuts (Settings → Capri Pose → desktop file/icon X/Y). For **open Explorer folder windows**, `IsExplorerFolderWindow` recognizes the `CabinetWClass`/`ExploreWClass` HWND owned by explorer.exe (without reading the directory name, item names or contents). New separate X/Y offsets for folder windows are in Settings.
4. **Window edge seating:** `CapriPerchWindowEdgeMode` offers current landing point, **left end** or **right end**. The side modes can use a 10px edge padding rather than the old 100px inset. Window following uses the same position after movement.
5. **Perch facing:** `CapriPerchFacingMode` offers keep prior direction, face left or face right for all seated surfaces. Original perch art faces right; the renderer explicitly mirrors the frame to face left. Optional `perch_blink_flipped.png` is mapped as an 8-frame clip; because the supplied art itself reportedly still faces right, it **also** receives a horizontal mirror in left-facing mode. Without the optional clip, the regular blink is mirrored instead. Short natural seated blinks are added, with the existing perch clip in between.
6. **Independent random micro-glitch:** Settings → Random Events → **MICRO GLITCH · IDLE & DUDUK** has a separate enable switch (default ON), interval (6–120s, default 24s), and chance (0–100%, default 45%). Idle uses native `glitch.png`; seated perch uses `perch_glitch.png`. An ~670ms cosmetic overlay is drawn **without calling SetScenePose** or altering landing, window anchors, taskbar/dock seating, gravity or floating lock. The old random walking, teleport and pose scheduler remains OFF by default.
7. **Settings migration and smoke:** V6 JSON lacking the new glitch fields gets V7 defaults without wiping existing pose/shadow preferences. Existing concise one-line smoke output remains. Additional pure tests check translated seat anchors, both titlebar ends, mirrored facing/blink policy, preference bounds, migration and independent glitch timing.

## V7 smoke hotfix and uploaded sprite audit (2026-11-25)

Owner's Windows check: main `Satou.Desktop.csproj` **built successfully**,
but the separate smoke project failed with **CS0165** at
`Program.cs(172,8)` (`fixedSeatB`). The cause was a `TrySeat(... out Point)`
assignment on the right side of short-circuit `&&` and then reading the
variable outside that expression. Both moving-window and left/right-edge
pairs are now evaluated independently. **This was a smoke-source issue,
not an application build failure.** The same V7 branch is updated; pull
the branch rather than creating another one.

The user-supplied `sprites.zip` was inspected directly. It contains **53
PNG assets** (with one enclosing `sprites/` folder). Confirmed native
perch frame sizes:

| Clip | Sheet dimension | Frames | Frame width |
|---|---|---:|---:|
| perch / perch_flipped | 11760 x 384 | 60 | 196 |
| perch_blink / perch_blink_flipped | 1568 x 384 | 8 | 196 |
| perch_talk / perch_talk_flipped | 11760 x 384 | 60 | 196 |
| perch_music / perch_music_flipped | 11760 x 384 | 60 | 196 |
| perch_glitch / perch_glitch_flipped | 2880 x 384 | 10 | 288 |

Visual/pixel comparison of the supplied first frames confirms
`*_flipped.png` changes the design but is **not horizontally
mirrored** relative to its companion art; the GDI `flipHorizontal`
transform must still be applied to face left. Optional alternate clip
mapping and safe fallbacks were expanded accordingly; the legacy
basic strips remain usable if any alternate is absent.

**Assets are user-provided and remain local.** The desktop loader expects
`workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites`.
Uploading a ZIP to ChatGPT does **not** install assets on the user's
Windows filesystem. If transferring them locally, make a backup of the
existing sprite folder before replacing any files. No copyrighted PNG
bytes were committed to the source branch.

The new Windows smoke rerun is still pending; no fabricated PASS count.

---

## Windows test (short terminal)

From the project root on the owner's Windows machine:

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v7-window-follow-facing-glitch
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

`-- --verbose` shows per-check details if desired. No need to repeat the
full Python regression *for a C#-only hotfix*, though it remains a final
integration gate before merge.

### Owner visual acceptance checklist

- [ ] Sit on a normal window; move it right/left/up/down. Capri remains seated at the **same point on the window** (no idle flash, no fall, no teleport), and follows even after modest resize.
- [ ] Click the Windows taskbar and the Satou dock: Capri stays in front. Click a normal app window and move it: Capri is still topmost. Occlusion only causes floating for significant new overlap, as in accepted V6.
- [ ] Sit on a **desktop folder icon** and on an open **File Explorer folder window**. Verify both; calibrate desktop icons with their original X/Y and Explorer folder windows with the new folder X/Y.
- [ ] Set window seating to **Ujung kiri**, then **Ujung kanan**. Each must place Capri at the requested end and continue to track the HWND during movement.
- [ ] Set seated facing to **Selalu hadap kiri** and **Selalu hadap kanan**. Watch perch and blinking: left must be genuinely mirrored; optional flipped blink art should align with the rest of the body.
- [ ] Set micro glitch interval to 6s and chance to 100% for QA. Watch both idle and sitting: glitch is brief and returns to **exactly the original state and support**. Disable micro glitch and confirm it stops. Older large random events stay OFF.
- [ ] Regression: V6 shadow, floating chance, drag `dangle`, window/file collisions, taskbar/dock seat and settings remain unchanged.

**Release gate:** Actual Windows .NET build, smoke and owner visual acceptance. Static source review alone does not prove the UI is smooth, perching follows a moved HWND in all DPI modes, or that Explorer's optional art is installed.
