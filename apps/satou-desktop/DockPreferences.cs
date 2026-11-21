using System;
using System.Drawing;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Satou.Desktop;

internal sealed record DockPreferences(string Theme = "dark", bool ShowName = true,
    bool TopMost = true, bool StartVisible = true, string SummonMode = "recall-hide",
    bool Collapsed = false, int? X = null, int? Y = null)
{
    internal static DockPreferences Default => new();
    [JsonIgnore]
    internal bool Valid => Theme is ("dark" or "light" or "violet" or "glass") &&
        SummonMode is ("recall-hide" or "toggle") &&
        (X == null && Y == null || X is >= -100000 and <= 100000 && Y is >= -100000 and <= 100000);

    internal static string PathFor(string root) => Path.Combine(root, "workspace", "avatar", "dock-preferences.json");
    internal static DockPreferences Load(string? root)
    {
        if (root == null) return Default;
        try
        {
            var file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 4096 ||
                (File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0) return Default;
            var value = JsonSerializer.Deserialize<DockPreferences>(File.ReadAllText(file));
            return value?.Valid == true ? value : Default;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException) { return Default; }
    }

    internal static bool Save(string? root, DockPreferences value)
    {
        if (root == null || !value.Valid) return false;
        string? temp = null;
        try
        {
            var file = PathFor(root);
            var folder = Path.GetDirectoryName(file)!;
            foreach (var path in new[] { Path.Combine(root, "workspace"), folder, file })
                if ((File.Exists(path) || Directory.Exists(path)) &&
                    (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0) return false;
            Directory.CreateDirectory(folder);
            temp = Path.Combine(folder, ".dock-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temp, JsonSerializer.Serialize(value));
            File.Move(temp, file, true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { return false; }
        finally
        {
            if (temp != null) try { File.Delete(temp); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }

    internal static Point Home(Rectangle dock, Size avatar, Rectangle area)
    {
        int x = dock.Left + (dock.Width - avatar.Width) / 2;
        int y = dock.Top - avatar.Height - 6;
        return new Point(Math.Clamp(x, area.Left, Math.Max(area.Left, area.Right - avatar.Width)),
            Math.Clamp(y, area.Top, Math.Max(area.Top, area.Bottom - avatar.Height)));
    }
}
