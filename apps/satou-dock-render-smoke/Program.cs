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
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine("FAIL: Windows dock rendering: " + error);
            return 1;
        }
    }
}
