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

            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("FAIL: Windows dock rendering: " + error);
            return 1;
        }
    }
}
