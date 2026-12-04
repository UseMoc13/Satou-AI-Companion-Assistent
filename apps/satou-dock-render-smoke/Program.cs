using System;
using System.Drawing;
using System.Windows.Forms;
using Satou.Desktop;

internal static class Program
{
    [STAThread]
    private static int Main()
    {
        ApplicationConfiguration.Initialize();
        int count = 0;
        try
        {
            foreach (var theme in new[] { "capricorn", "cyberchip", "dark" })
            foreach (var orientation in new[] { "horizontal", "vertical" })
            foreach (var mode in new[] { "normal", "compact", "collapsed" })
            foreach (var direction in new[] { "bottom-to-top", "top-to-bottom", "stacked" })
            {
                var pref = DockPreferences.Default with {
                    Theme = theme, Orientation = orientation,
                    Compact = mode == "compact", Collapsed = mode == "collapsed",
                    VerticalTextDirection = direction, ScalePercent = 100,
                    NameMode = "custom", CustomName = "Capri",
                    TopMost = false
                };
                using var dock = new CompanionDock(pref, () => { }, () => { },
                    () => { }, _ => { });
                dock.ShowInTaskbar = false;
                dock.Show();
                dock.UpdateStatus("Capri Desktop","idle",true);
                Application.DoEvents();
                using var bitmap = new Bitmap(
                    Math.Max(1,dock.Width), Math.Max(1,dock.Height));
                dock.DrawToBitmap(bitmap,new Rectangle(Point.Empty,dock.Size));
                if (dock.NamePaintFailures > 0)
                    throw new InvalidOperationException("Nameplate failed to render.");
                dock.AllowClose();
                dock.Close();
                count++;
            }
            Console.WriteLine("PASS: " + count +
                " Windows dock rendering checks (theme/orientation/mode/text).");
            // Optional local Capri artwork renderer regression checks.
            // No network fetching or hidden downloads occur in this process.
            var root = Directory.GetCurrentDirectory();
            var catalog = Path.Combine(root, "workspace", "avatar", "packs",
                "capri-desktop", "third_party", "CapriCore", "assets",
                "capri", "sprites", "v1", "runtime-sprite-set.json");
            if (File.Exists(catalog))
            {
                // Core is exposed as a separate virtual character, without
                // copying it into a duplicate pack folder.
                if (!AvatarPackStore.CoreAvailable(root) ||
                    !AvatarPackStore.List(root).Contains(AvatarPackStore.CorePackId) ||
                    !AvatarPackStore.List(root).Contains("capri-desktop"))
                    throw new InvalidOperationException("Split Capri pack discovery failed.");
                if (!AvatarPackStore.TryLoad(root, "capri-desktop",
                    out var originalDesktop, out var desktopStatus) ||
                    originalDesktop == null)
                    throw new InvalidOperationException("Original Desktop pack is unreadable: " + desktopStatus);
                originalDesktop.Dispose();
                bool archiveDenied = false;
                try { AvatarPackStore.Archive(root, AvatarPackStore.CorePackId); }
                catch (System.IO.InvalidDataException) { archiveDenied = true; }
                if (!archiveDenied)
                    throw new InvalidOperationException("Virtual Core pack must not be archived.");
                bool originalProtected = false;
                try { AvatarPackStore.Archive(root, "capri-desktop"); }
                catch (System.IO.InvalidDataException) { originalProtected = true; }
                if (!originalProtected)
                    throw new InvalidOperationException("Desktop pack must protect the imported Core library.");
                Console.WriteLine("PASS: Capri Desktop and CapriCore discovered as separate safe models.");
                if (!CapriVisualAssets.TryOpen(root, out var core, out var report) ||
                    core == null)
                    throw new InvalidOperationException("Imported Capri assets failed: " + report);
                using (core)
                using (var sample = new Bitmap(280, 310))
                using (var g = Graphics.FromImage(sample))
                {
                    var names = new[] {
                        "capri-idle-happy.png", "capri-idle-thinking.png",
                        "capri-idle-attentive.png", "capri-idle-concerned.png",
                        "capri-idle-surprised.png", "capri-idle-blink_closed.png",
                        "capri-idle-skeptical.png", "capri-idle-excited.png",
                        "capri-idle-focused.png", "capri-idle-sad.png",
                        "capri-dock-left.png", "capri-dock-right.png"
                    };
                    foreach (var file in names)
                        if (!core.TryDraw(g, file, 270, sample.Width, sample.Height))
                            throw new InvalidOperationException("Cannot draw Core: " + file);
                    if (!core.HasIntro ||
                        !core.TryDrawIntro(g, 0, 270, sample.Width, sample.Height) ||
                        !core.TryDrawIntro(g, 2000, 270, sample.Width, sample.Height) ||
                        !core.TryDrawIntro(g, 2900, 270, sample.Width, sample.Height) ||
                        core.TryDrawIntro(g, 3100, 270, sample.Width, sample.Height))
                        throw new InvalidOperationException("CapriCore intro frame/timing failed.");
                    Console.WriteLine("PASS: 12 imported CapriCore expressions/poses and 7-frame intro.");
                }
            }
            else
                Console.WriteLine("SKIP: optional CapriCore art not imported yet; base dock tests still apply.");

            // S11-D2B2: imported Desktop animations are tested independently
            // from the static CapriCore expression catalog.
            if (CapriDesktopAnimations.TryOpen(root, out var desktopArt) &&
                desktopArt != null)
            {
                using (desktopArt)
                using (var sample = new Bitmap(280, 320))
                using (var g = Graphics.FromImage(sample))
                {
                    foreach (var clip in new[] { "blink", "grin", "arrive", "walk" })
                        if (!desktopArt.Draw(g, clip, 0, 270,
                            sample.Width, sample.Height))
                            throw new InvalidOperationException(
                                "Cannot draw original Capri Desktop animation: " + clip);
                    if (desktopArt.Draw(g, "arrive", 2000, 270,
                        sample.Width, sample.Height) ||
                        !desktopArt.Draw(g, "walk", 2000, 270,
                        sample.Width, sample.Height) ||
                        CapriPoseFamily.Select("modern", "speaking",
                            "voice", false, 1000, -1).MouthFile != "idle_mouth.png" ||
                        CapriPoseFamily.Select("modern", "idle",
                            "avatar.clicked", false, 1000, 200).BaseFile != "idle.png" ||
                        CapriPoseFamily.Select("classic", "idle",
                            "avatar.clicked", false, 1000, 200).BaseFile != "grin.png" ||
                        CapriPoseFamily.Select("classic", "idle",
                            "avatar.summoned", false, 1000, 200).BaseFile != "arrive.png")
                        throw new InvalidOperationException(
                            "Desktop clip timing or event isolation failed.");
                    Console.WriteLine(
                        "PASS: 4 original Capri Desktop strips, timed clips and separate event routing.");
                    // S11-D2B3: render the *actual user-imported* modern
                    // and classic PNGs as a single compatible family.
                    foreach (var preset in new[] {
                        CapriPoseFamily.Modern, CapriPoseFamily.Classic
                    })
                    {
                        var blinkAt = preset == CapriPoseFamily.Modern ? 3500L : 3125L;
                        var phases = new[] { "idle", "recording", "processing", "speaking" };
                        foreach (var phase in phases)
                        {
                            g.Clear(Color.Transparent);
                            if (!desktopArt.DrawStanding(g, preset, phase, "voice",
                                true, 2000L, -1L, 270, sample.Width, sample.Height))
                                throw new InvalidOperationException(
                                    "Cannot render " + preset + " standing " + phase);
                        }
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, preset, "idle", "idle",
                            true, blinkAt, -1L, 270, sample.Width, sample.Height))
                            throw new InvalidOperationException(
                                "Cannot render " + preset + " aligned native blink");
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, preset, "idle", "avatar.clicked",
                            true, 2222L, 200L, 270, sample.Width, sample.Height))
                            throw new InvalidOperationException(
                                "Cannot render " + preset + " consistent click reaction");
                    }
                    Console.WriteLine(
                        "PASS: 2 standing families: idle, recording, processing, speaking, blink and click.");

                    // S11-D2B4: actual imported mouth overlay, quiet mode,
                    // Classic grin/arrive crossfade, no user text/audio needed.
                    foreach (var pose in new[] { "modern", "classic" })
                    {
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, pose, "speaking", "voice",
                            true, 3000, -1, 270,
                            sample.Width, sample.Height, 4))
                            throw new InvalidOperationException(
                                "Cannot render playback-aware " + pose + " mouth");
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, pose, "speaking", "voice",
                            true, 3000, -1, 270,
                            sample.Width, sample.Height, -1))
                            throw new InvalidOperationException(
                                "Cannot render closed-mouth " + pose + " fallback");
                    }
                    foreach (var reaction in new[] { "avatar.clicked", "avatar.summoned" })
                    {
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, "classic", "idle", reaction,
                            true, 3000, reaction == "avatar.clicked" ? 810 : 850,
                            270, sample.Width, sample.Height, -1))
                            throw new InvalidOperationException(
                                "Classic reaction crossfade failed: " + reaction);
                    }
                    Console.WriteLine(
                        "PASS: 2 pose-specific mouth overlays, closed lips, and Classic reaction crossfades.");

                    // S11-D2B5: render actual native 12-frame leave art
                    // independently of the dock UI and with correct pivot.
                    if (!desktopArt.HasClassicLeave)
                        throw new InvalidOperationException(
                            "Original Capri Desktop leave.png unavailable or invalid");
                    foreach (var index in new[] { 0, 5, 11 })
                    {
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, "classic", "idle", "idle",
                            false, 1000, -1, 270, sample.Width, sample.Height,
                            -1, new CapriDockTransition.Frame(
                                "leave.png", index, 1f, false)))
                            throw new InvalidOperationException(
                                "Native Capri leave frame failed: " + index);
                    }
                    foreach (var alpha in new[] { 1f, 0.5f, 0.05f })
                    {
                        g.Clear(Color.Transparent);
                        if (!desktopArt.DrawStanding(g, "modern", "idle", "idle",
                            false, 1000, -1, 270, sample.Width, sample.Height,
                            -1, new CapriDockTransition.Frame(
                                null, 0, alpha, false)))
                            throw new InvalidOperationException(
                                "Modern pose-preserving fade failed: " + alpha);
                    }
                    Console.WriteLine(
                        "PASS: Classic 12-frame leave and Modern same-body fade rendering.");

                    // S11-D2B6: procedural lines/pixels render without
                    // PNGs or mouse/keyboard interaction.
                    using (var fxImage = new Bitmap(380, 210))
                    using (var fxCanvas = Graphics.FromImage(fxImage))
                    {
                        var palette = DockTransitPolicy.Palette("capri-desktop");
                        foreach (var effect in new[] { "electric", "glitch" })
                        {
                            fxCanvas.Clear(Color.Black);
                            DockTransitFx.Draw(fxCanvas,
                                new Point(25, 85), new Point(344, 125),
                                .55f, effect, "high",
                                palette.Primary, palette.Secondary);
                            bool found = false;
                            for (int y = 65; y < 150 && !found; y += 3)
                                for (int x = 20; x < 350 && !found; x += 3)
                                    found = fxImage.GetPixel(x, y).ToArgb() !=
                                        Color.Black.ToArgb();
                            if (!found)
                                throw new InvalidOperationException(
                                    "Teleport " + effect + " produces no visible pixels.");
                        }
                        fxCanvas.Clear(Color.Black);
                        DockTransitFx.Draw(fxCanvas,
                            new Point(30, 75), new Point(340, 125),
                            .55f, "off", "medium", palette.Primary, palette.Secondary);
                        if (fxImage.GetPixel(30, 75).ToArgb() !=
                            Color.Black.ToArgb())
                            throw new InvalidOperationException(
                                "Off mode must not draw any overlay.");
                        Console.WriteLine(
                            "PASS: electric/glitch overlay draws while Off mode remains transparent.");
                    }

                }
            }
            else
                Console.WriteLine("SKIP: original Capri Desktop strips not installed locally.");

            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("FAIL: Windows dock rendering: " + error);
            return 1;
        }
    }
}
