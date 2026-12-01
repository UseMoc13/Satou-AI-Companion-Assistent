using System;
using System.IO;
using System.Text;

namespace Satou.Desktop;

// A local visual preference only, separate from voice/tool permissions.
internal static class CapriHeadPatPreferences
{
    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-headpat-v1.txt");

    private static bool SafePath(string path)
    {
        for (string? p = Path.GetFullPath(path); p != null; p = Path.GetDirectoryName(p))
        {
            try
            {
                if ((File.GetAttributes(p) & FileAttributes.ReparsePoint) != 0) return false;
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
            if (Path.GetDirectoryName(p) == p) break;
        }
        return true;
    }

    internal static bool Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return false;
        try
        {
            var path = PathFor(root);
            if (!SafePath(path)) return false;
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length != 4) return false;
            Span<byte> bytes = stackalloc byte[4];
            stream.ReadExactly(bytes);
            return bytes.SequenceEqual("true"u8);
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return false; }
    }

    internal static bool Save(string? root, bool enabled)
    {
        if (string.IsNullOrWhiteSpace(root)) return false;
        string? temporary = null;
        try
        {
            var path = PathFor(root);
            if (!SafePath(path)) return false;
            var folder = Path.GetDirectoryName(path)!;
            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder, ".headpat-" + Guid.NewGuid().ToString("N") + ".tmp");
            using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                stream.Write(enabled ? "true"u8 : "false"u8);
            File.Move(temporary, path, overwrite: true);
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return false; }
        finally
        {
            if (temporary != null)
                try { File.Delete(temporary); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
        }
    }
}
