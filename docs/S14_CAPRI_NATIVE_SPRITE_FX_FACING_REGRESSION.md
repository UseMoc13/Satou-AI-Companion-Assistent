# S14 Capri — Native Sprite / Random FX / Facing Regression Checklist

Base: `feature/s14-capri-idle-laydown-glitch-consistency`.

## Runtime changes
- Perch and laydown normal blink use randomized local idle scheduling (when Blink enabled) instead of a fixed modulo pulse. Perch glitch and perch blink glitch remain separately weighted by the existing Micro Glitch controls; neither cancels the seat.
- Random turn only changes facing while Capri physics is floating locked and in idle. It cannot turn when seated, lying, falling, walking, or dragging.
- Sprite variants are resolved from the unflipped family at render time; left facing uses the native `*_flipped` when available, including standing `idle_blink_glitch`, seated blink/glitch, native leave and arrive. The existing GDI mirror still produces left-facing orientation.
- Surface random teleport uses the configured Capri FX independently of dock summon/hide/recall scope, while preserving native `perch_leave`, `perch_arrive`, and `laydown_leave` / flipped strips. The destination laydown reform accent remains `laydown_glitch` because no native laydown arrive is registered.
- Dock recall/hide also samples pose-native leave/arrive frames when a surface pose is involved; Ribbons or other selected overlay still runs.
- Active short native blink/glitch overrides idle render cadence; Eco may still limit frames by its global performance policy.

## Manual Windows acceptance (NOT run here)
1. Confirm sprite files exist under `workspace/avatar/packs/capri-desktop/third_party/capri-desktop/assets/sprites`. The GitHub repo does not contain the original PNG assets.
2. Build `dotnet build apps/satou-desktop/Satou.Desktop.csproj` and run the desktop smoke project.
3. Set random events on, Blink on, Micro Glitch on; on perch verify `perch_blink`, `perch_glitch`, and `perch_blink_glitch` can appear without seat motion. Repeat for laydown blink/glitch.
4. Set random turn at a short interval with a high chance. Check facing changes only while idle floating, not on a taskbar, window, folder, while walking or while lying.
5. Turn avatar left/right during idle/perch/laydown; confirm native flipped art and blink/glitch follow direction.
6. With Capri Ribbons selected, trigger manual and random surface teleport: perch leave -> overlay travel -> perch arrive; laydown leave -> overlay travel -> laydown glitch reform. Repeat flipped.
7. Trigger dock recall from a perched/lying surface, then recall to dock-seat landing. Verify pose-specific leave and arrive alongside chosen dock FX.
8. Test Fast/Normal/Dramatic and Eco/Balanced, cancel/restart, settings persistence, and no standing-idle flash during surface transit.

## Remaining verification
- No `.png` source images are tracked in the current repository tree. Asset dimensions and visual pivot alignment require the user's local sprite folder.
- Windows .NET build, animated presentation, timing and multi-monitor behavior have not been executed in this environment.
