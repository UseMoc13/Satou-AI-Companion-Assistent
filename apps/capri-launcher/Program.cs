using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;

internal static class Program
{
    [DllImport("user32.dll", CharSet = CharSet.Unicode)]
    private static extern int MessageBox(IntPtr owner, string message, string title, uint type);

    private static int Fail(string message)
    {
        MessageBox(IntPtr.Zero, message, "Capri", 0x00040010);
        return 1;
    }

    private static async Task<int> Main()
    {
        try
        {
            var root = FindProjectRoot();
            if (root is null)
                return Fail("Folder proyek Capri tidak ditemukan. Buka Capri.exe dari dalam folder proyek.");
            var desktop = Path.Combine(root, "apps", "satou-desktop", "bin", "Debug",
                "net10.0-windows", "Satou.Desktop.dll");
            if (!File.Exists(desktop))
                return Fail("Build desktop Capri belum tersedia. Jalankan Build-CapriExe.ps1 dulu.");

            var python = FindPython(root);
            if (python is null)
                return Fail("Python Capri tidak ditemukan. Aktifkan instalasi Python yang biasa dipakai Capri.");

            var hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(root.ToUpperInvariant())));
            using var singleSession = new Mutex(false, @"Local\CapriLauncher-" + hash, out bool first);
            if (!first) return Fail("Capri sudah berjalan.");

            var start = new ProcessStartInfo(python)
            {
                WorkingDirectory = root,
                UseShellExecute = false,
                CreateNoWindow = true,
                RedirectStandardInput = true,
                RedirectStandardOutput = true,
                RedirectStandardError = true
            };
            foreach (var arg in new[] { "-u", "main.py", "--voice", "--avatar", "--character", "capri" })
                start.ArgumentList.Add(arg);
            start.Environment["SATOU_CAPRI_WINDOWED_LAUNCH"] = "1";
            start.Environment["PYTHONIOENCODING"] = "utf-8";
            using var child = Process.Start(start);
            if (child is null) return Fail("Sesi Capri tidak dapat dimulai.");
            child.StandardInput.Close();
            // Drain both pipes without storing prompts, transcripts or provider data.
            await Task.WhenAll(child.StandardOutput.BaseStream.CopyToAsync(Stream.Null),
                child.StandardError.BaseStream.CopyToAsync(Stream.Null), child.WaitForExitAsync());
            return child.ExitCode == 0 ? 0 : Fail(
                $"Capri berhenti (kode {child.ExitCode}). Untuk diagnosis, jalankan Start-Capri-Full.cmd.");
        }
        catch (Exception ex) when (ex is Win32Exception or IOException or UnauthorizedAccessException
                                  or InvalidOperationException)
        {
            return Fail("Capri gagal dimulai. Jalankan Start-Capri-Full.cmd untuk melihat diagnosis.");
        }
    }

    private static string? FindProjectRoot()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        for (; dir is not null; dir = dir.Parent)
            if (File.Exists(Path.Combine(dir.FullName, "main.py")) &&
                File.Exists(Path.Combine(dir.FullName, "satou", "cli.py")))
                return dir.FullName;
        return null;
    }

    private static string? FindPython(string root)
    {
        var venv = Path.Combine(root, ".venv", "Scripts", "python.exe");
        if (File.Exists(venv)) return venv;
        foreach (var entry in (Environment.GetEnvironmentVariable("PATH") ?? "").Split(Path.PathSeparator))
        {
            var directory = entry.Trim().Trim('"');
            if (!Path.IsPathFullyQualified(directory) ||
                directory.Contains("WindowsApps", StringComparison.OrdinalIgnoreCase)) continue;
            var candidate = Path.Combine(directory, "python.exe");
            if (File.Exists(candidate)) return candidate;
        }
        return null;
    }
}
