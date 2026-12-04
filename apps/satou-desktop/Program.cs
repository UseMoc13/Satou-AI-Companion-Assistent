using System;
using System.IO;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace Satou.Desktop;

internal static class Program
{
    private static int warningShown;

    [STAThread]
    private static int Main(string[] args)
    {
        ApplicationConfiguration.Initialize();

        // A recoverable WinForms UI exception must not silently terminate the
        // avatar while the authoritative Python voice process keeps running.
        // Never log chat packets or user content: only local exception details.
        Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
        Application.ThreadException += (_, e) => {
            LogDesktopException("WinForms UI", e.Exception);
            if (Interlocked.Exchange(ref warningShown, 1) == 0)
                MessageBox.Show(
                    "Antarmuka Satou mengalami error tetapi proses desktop masih berjalan." +
                    "\nLog lokal tersedia di %LOCALAPPDATA%\\Satou\\desktop-errors.log." +
                    "\nJika tampilan tidak responsif, tutup lalu jalankan ulang secara normal.",
                    "Satou — Kesalahan antarmuka",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
        };
        AppDomain.CurrentDomain.UnhandledException += (_, e) => {
            if (e.ExceptionObject is Exception exception)
                LogDesktopException("Unhandled (fatal)", exception);
        };
        TaskScheduler.UnobservedTaskException += (_, e) => {
            LogDesktopException("Background task", e.Exception);
            e.SetObserved();
        };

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
        // Standalone dotnet run is a VISUAL PREVIEW, not the Python voice
        // owner. Permit an explicit Capri visual preview without pretending
        // that this activates Chat/Mic/AI or granting any tool permission.
        if (args.Length == 1 && args[0] == CapriPreviewIdentityPolicy.PreviewArgument)
        {
            if (Environment.GetEnvironmentVariable("SATOU_VISUAL_EVENTS_STDIN") == "1")
                return 2; // managed voice character identity is authoritative
            Environment.SetEnvironmentVariable("SATOU_PREVIEW_PACK",
                CapriPreviewIdentityPolicy.PreviewPack);
        }
        else if (args.Length != 0)
        {
            MessageBox.Show(
                "Untuk Capri lengkap dengan Mic dan Chat, jalankan:\n" +
                CapriPreviewIdentityPolicy.VoiceLaunchCommand +
                "\n\nUntuk preview visual Capri saja: " +
                "dotnet run --project apps/satou-desktop/Satou.Desktop.csproj -- --preview-capri",
                "Capri: cara menjalankan",
                MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 2;
        }
        Application.Run(new AvatarForm());
        return 0;
    }

    // Bounded, local, content-free diagnostics. These codes contain NO
    // user prompt, voice transcript, file path, screen, or JSON packet.
    internal static void LogDesktopLifecycle(string code)
    {
        if (string.IsNullOrEmpty(code) || code.Length > 72) return;
        foreach (char c in code)
            if (!(char.IsAsciiLetterOrDigit(c) || c is '_' or '-'))
                return;
        try
        {
            string folder = Path.Combine(
                Environment.GetFolderPath(
                    Environment.SpecialFolder.LocalApplicationData), "Satou");
            Directory.CreateDirectory(folder);
            string path = Path.Combine(folder, "desktop-errors.log");
            if (File.Exists(path) && new FileInfo(path).Length > 256_000)
                File.Move(path, path + ".previous", overwrite: true);
            File.AppendAllText(path,
                DateTimeOffset.Now.ToString("O") + " lifecycle " +
                code + Environment.NewLine);
        }
        catch (Exception)
        {
            // Diagnostics must never kill the desktop or voice process.
        }
    }

    private static void LogDesktopException(string source, Exception error)
    {
        try
        {
            var root = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Satou");
            Directory.CreateDirectory(root);
            var path = Path.Combine(root, "desktop-errors.log");
            if (File.Exists(path) && new FileInfo(path).Length > 256_000)
                File.Move(path, path + ".previous", overwrite: true);
            File.AppendAllText(path, DateTimeOffset.Now.ToString("O") + " " +
                source + " " + error.GetType().FullName + Environment.NewLine +
                error.ToString() + Environment.NewLine + Environment.NewLine);
        }
        catch (Exception) {
            // Logging must not trigger a second unhandled UI exception.
        }
    }
}
