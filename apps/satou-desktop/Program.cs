using System;
using System.IO;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class Program
{
    [STAThread]
    private static int Main(string[] args)
    {
        ApplicationConfiguration.Initialize();
        if (args.Length == 1 && args[0] == "--check-capri-render")
        {
            foreach (var start in new[] { Directory.GetCurrentDirectory(), AppContext.BaseDirectory })
            {
                var current = new DirectoryInfo(start);
                for (int i = 0; current != null && i < 12; i++, current = current.Parent)
                {
                    if (File.Exists(Path.Combine(current.FullName, "satou", "settings.py")))
                        return CapriRenderCheck.Run(current.FullName);
                }
            }
            return 2;
        }
        Application.Run(new AvatarForm());
        return 0;
    }
}
