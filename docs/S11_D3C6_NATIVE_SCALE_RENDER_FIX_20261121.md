# S11-D3C6 — Native Scale, Taskbar Overhang and Renderer Diagnostics

Based on D3C5 user screenshots. All event clips now use the global display-height scale without pose-specific multipliers. Original 250px lying and 384px standing cells keep their own proportions. The transparent Capri viewport accommodates the widest known 440px event cell.

Taskbar placement is now anchored by the pose, allowing bounded overflow below the physical display, with at least 48px of the form still visible. The same overflow allowance applies to Capri Desktop dragging and movement so an actor can leave its taskbar position without snapping home. Other visual packs retain ordinary bounds.

Horizontal drag updates facing during the drag and at release. A grab cancels pending scene teleport. Rendering uses a saved/restored Graphics transform to mirror the sprite; the perch X offset is mirrored too. Walking frames take priority during horizontal movement; a missing or invalid walk strip is reported rather than silently presented as a successful animation.

The upstream walk.png was inspected: 2880x384, 12 cells of 240x384. D3C6 introduces an explicit Windows GDI+ rendering diagnostic that reads the locally installed artwork, renders multiple frame ages into bitmaps, checks for nonempty changing frames and compares both horizontal orientations. It does not start voice or load anything from the network.

## Windows checks

    git fetch origin
    git switch --track origin/feature/s11-d3c6-native-scale-render-fix
    dotnet run --project apps/satou-desktop-smoke/Satou.Desktop.Smoke.csproj
    dotnet build apps/satou-desktop/Satou.Desktop.csproj
    dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --check-capri-render
    Get-Content workspace/avatar/capri-render-check.txt
    python main.py --voice --avatar

Inspect actual taskbar alignment for both perch and laydown, horizontal drag direction reversal (including dangle and seated poses), manual left/right walking in both Capri pose families, and walking after taskbar overhang. The report records local PNG dimensions, visible changing frames and mirroring. A failed report must be investigated rather than treating the GUI as fixed. The Windows build, diagnostics and visuals still require real-device verification.

No upstream artwork is bundled. Original Capri Desktop: https://github.com/lachydotmcg/capri-desktop — original license and required attribution continue to apply.