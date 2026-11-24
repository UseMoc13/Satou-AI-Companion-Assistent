# Avatar V5 — persistent customizable shadow and reliable surface contact

**Base:** `feature/s13-avatar-v4-landing-shadow-diagnostics`

**Status:** implementation committed; **Windows .NET build, smoke and visual QA for V5 are pending**. The latest owner-reported V4 baseline was a successful desktop build and **460/460 smoke checks**. The owner also reported successful taskbar/dock seating but failures with file icons/windows and shadow settings. Previous Python full-suite baseline: **2,898 tests, 3 skipped**. These are *V4* results, not evidence that V5 visuals work.

## Requested behavior

- **Capri Modern default** and original held-drag `dangle` art/facing remain unchanged.
- **Shadow is continuously available on native Capri Modern idle, floating, walking, falling, seated and held-drag poses**, matching the active sprite frame. It does not have a random on/off timer; teleport transitions may hide it briefly. Its offsets can follow floating bobbing.
- Settings → Capri → **SHADOW / AFTERIMAGE** provides a color picker, opacity **0–100%**, count **1–4**, and X/Y displacement **-100..100px**. Changing values triggers avatar redraw; all are stored in local `workspace/avatar/behavior-preferences.json` and validated on load. `Reset bayangan` restores all five settings. Prior V4 preferences remain compatible; new X/Y values default to (22, 4).
- **Landing on windows** now has a native-geometry fallback when legacy `TryPlaceOnTop` rejects a narrow/low titlebar, and both landing and follow use consistent fallbacks. Maximized/fullscreen windows are still excluded by the existing policy (testing should use a regular restored window).
- **Landing on desktop icons** adds a bounded fallback to `LVM_GETITEMPOSITION` if Explorer does not return a full item rectangle, expands the scan from 160 to 400 icons with a 180ms time budget, and does not reject a candidate based on potentially misleading window-occlusion geometry. **Names, contents and images of the user's files are never read.**
- Fresh drops allow up to 56px vertical correction when the visible body barely passes a window, icon, dock or taskbar ledge. Ordinary falling remains strict at 12px; candidate selection prefers the nearest contact.
- **Seated → floating:** on a genuinely new covering window, Capri locks floating **before** clearing the seat, retaining always-on-top. Her idle silhouette shifts into the visible work area rather than remaining mostly behind the taskbar. Overlap is baselined at landing instead of after the grace interval, so opening a window immediately after landing is observable. Floating then remains until a new drag/event.

## Short Windows test

From the repository root:

```powershell
git fetch origin
git switch --track origin/feature/s13-avatar-v5-floating-shadow-surface-reliability
dotnet build apps/satou-desktop/Satou.Desktop.csproj
dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
python main.py --voice --avatar --character capri
```

If the branch is already checked out, use `git pull --ff-only` instead of `git switch --track`.

The smoke test prints only **one PASS line** by default. Use `-- --verbose` for individual assertions. No new Python code was changed; the Python full regression may be repeated as an integration gate.

### Manual acceptance (record each independently)

1. Float Capri in upper screen using the existing 12% chance/three-release rule; leave it idle. Change shadow to `#FF00AA`, then `#00FF88`, opacity 0 then 85%, X from -50 to +50 and Y from -40 to +40. Confirm the **actual shadow** moves and changes and persists after restart. Verify the matching afterimage also appears during seated, falling, walking and drag poses.
2. Drag from upper screen above a **regular non-maximized application window**, release near its top edge. Confirm perched pose persists, then move the window and confirm Capri follows.
3. Drag above a visible Explorer desktop icon/shortcut and release near its top edge. Confirm `perch` triggers and stays on the icon. Try left/right portions of the icon as well.
4. Confirm taskbar and Satou dock landing still work. While Capri sits on taskbar, open/move a covering app window: Capri should rise into always-on-top locked floating (not an ordinary idle/fall), and remain hovering after the app closes. If the window does not actually cover Capri, it should remain seated.
5. Confirm original drag `dangle`, no unexpected random emotes and no extra terminal spam.

**Limitations:** Windows Explorer hosts can vary, and remote `SysListView32` icon geometry may be unavailable on some versions/security setups. In that case icon landing still fails closed and we need *Windows-side geometry diagnostics*, rather than pretending a synthetic smoke test proves icon support. Window/icon manual visual acceptance remains the release gate. Do not merge to main until those checks pass.
