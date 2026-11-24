# Avatar V2 — Capri Modern floating lock, desktop surface seating and concise smoke output

Branch: `feature/s13-avatar-v2-grounded-float-lock-surfaces`
Base: `feature/s13-avatar-v1-capri-modern-physics-aura`
Status: **source changes committed; owner Windows build/smoke/visual acceptance pending**.
No modification to Groq Companion, Qwen Assistant, Python voice, user databases, or tool permissions.

## Behavior

- **Floating lock:** repeated upper-screen releases or the configured 12% chance enter perpetual standing-idle floating. The previous five-second expiry is removed. The same lock survives being grabbed and dropped at a different point; native drag `dangle.png` remains active only while dragging. Teleport, recall/summon, explicit pose change or other state-reset action can end floating.
- **Gravity and perching:** if not floating and the mouse is released, Capri falls vertically. A top-edge crossed by the avatar center can seat Capri using existing native `perch.png` on an eligible visible application window, the Satou dock, desktop Shell icon, or bottom taskbar; otherwise the screen floor provides a fallback perch. Window rest follows the supporting app; dock rest follows the dock. Seated rest uses native seated pivot and remains until disturbed, not the old timed emote expiration.
- **Desktop icons:** only Explorer `SysListView32` item rectangles are read via bounded read-only Shell ListView messages. **No filename, file bytes, icon image, selection, file operation or user memory is read.** Maximum 160 geometries, 450ms cache, 30–40ms per-message timeout. If Explorer uses a different UI host or process access is denied, icon landing is unavailable and gravity safely continues.
- **Obstruction:** if an application covers the visible seated body, Capri exits the seat without hiding, immediately enters permanent floating and uses always-on-top z-order. Desktop background/taskbar shell layers are explicitly excluded from "obstructions". Support disappearing or moving beyond reach also falls back to floating (dock/icons) or gravity (window).
- **Shadow:** derive a true **black alpha silhouette** from the *same* 116×384 Modern idle frames. Its two delayed offsets track idle bobbing/floating sway behind the matching body. Classic and CapriCore clips are not mixed in. Existing Modern lip overlay and drag dangle are preserved.
- **Random scene poses/events:** listed but OFF by default in this avatar QA phase; calibration preview is still available. Optional manual QA opt-in via `SATOU_CAPRI_POSE_EVENTS_ENABLED=1`. Floating/physics are unrelated to the old random-event scheduler.

## Tests on Windows (short terminal output)

From the project root, with a clean working tree:

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v2-grounded-float-lock-surfaces
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python -m scripts.run_h21_validation --mode full --deep
python main.py --voice --avatar --character capri
```

**Smoke output is one summary line by default**, e.g. `PASS: [AVATAR SMOKE] checks=N | failures=0 | detail=hidden (--verbose)`. `N` is the actual number of checks and must not be predicted. To inspect every smoke check:

```powershell
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj -- --verbose
```

Live manual observations to record:
1. Drag still uses original `dangle` art/facing. Normal drop falls; third upper-screen release produces long-lived floating. Drag while floating and release again; it remains floating.
2. Shadow follows Modern bobbing, remains black, and stays behind the sprite; mouth overlay unaffected.
3. Falling from above lands in `perch` pose on a normal window, bottom taskbar, own dock, and an unobscured icon on the actual Windows desktop; hidden icons are ignored.
4. Move/resize supporting window or dock. When another application overlaps Capri's seated body, she becomes always-on-top floating with no hide/dock jump. Fullscreen, 100%/150% DPI and a second monitor should be checked.
5. Teleport exits floating. No ambient pose/random-event activation. Chat, Supertonic, STT and tools remain unaffected.

**Release gate:** .NET build and smoke pass; full Python regression passes; owner verifies live Windows visuals. The code changes and pure smoke assertions alone do **not** prove shell icon visibility, physical docking, smooth z-order, GPU load, or Windows runtime compatibility.

## Mapping and technical notes

Files changed/additions: `CapriGravityMotion.cs`, `CapriLandingGeometry.cs`, `CompanionDesktopIconSurfaces.cs`, `CapriDesktopAnimations.cs`, `CompanionWindowSurfaces.cs`, `AvatarForm.cs`, and desktop smoke. The original artist assets remain local under `workspace/avatar/packs/capri-desktop/third_party/.../assets/sprites`. No copied artwork is committed. No SFX/audio work is included in this increment.
