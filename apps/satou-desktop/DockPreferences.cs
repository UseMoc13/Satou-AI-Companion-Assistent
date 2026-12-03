using System;
using System.Drawing;
using System.IO;
using System.Text.RegularExpressions;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Satou.Desktop;

internal sealed record DockPreferences(string Theme = "dark", bool ShowName = true,
    bool TopMost = true, bool StartVisible = true, string SummonMode = "recall-hide",
    bool Collapsed = false, int? X = null, int? Y = null,
    string Orientation = "horizontal", int ScalePercent = 100,
    bool ShowStatus = true, int OpacityPercent = 100, string Glow = "medium",
    bool LockPosition = false, bool Compact = false,
    string VerticalTextDirection = "bottom-to-top",
    string NameMode = "first-word", string CustomName = "",
    string SpawnSide = "auto", int DimOpacityPercent = 40, bool Dimmed = false,
    bool Modular = true, bool MusicEnabled = true, bool MusicAutoExpand = true,
    bool MusicSpotify = true, bool MusicBrowser = true, bool MusicCollapsePaused = false,
    bool MusicShowTitle = true, bool MusicOther = true,
    bool MusicAvatarEnjoyment = true, bool MusicAvatarNotes = true)
{
    internal static DockPreferences Default => new();
    [JsonIgnore]
    internal int EffectiveOpacityPercent => Dimmed ? Math.Min(OpacityPercent, DimOpacityPercent) : OpacityPercent;

    internal DockPreferences ToggleDim() => this with { Dimmed = !Dimmed };

    internal bool OnlyOpacityDiffers(DockPreferences other) =>
        (this with { OpacityPercent = other.OpacityPercent,
            DimOpacityPercent = other.DimOpacityPercent, Dimmed = other.Dimmed }) == other;

    [JsonIgnore]
    internal bool Valid => Theme is ("dark" or "light" or "violet" or "glass" or "capricorn" or "cyberchip") &&
        Orientation is ("horizontal" or "vertical") &&
        VerticalTextDirection is ("bottom-to-top" or "top-to-bottom" or "stacked") &&
        NameMode is ("first-word" or "full" or "custom") &&
        ValidCustomName(CustomName) &&
        SpawnSide is ("auto" or "top" or "bottom" or "left" or "right") &&
        ScalePercent is >= 70 and <= 180 &&
        OpacityPercent is >= 5 and <= 100 && DimOpacityPercent is >= 5 and <= 100 && Glow is ("off" or "low" or "medium" or "high") &&
        SummonMode is ("recall-hide" or "toggle") &&
        (X == null && Y == null || X is >= -100000 and <= 100000 && Y is >= -100000 and <= 100000);

    // Only the visual dock label changes. AI identity, model routing,
    // prompts, memories and character manifests remain untouched.
    internal static bool ValidCustomName(string? value) =>
        value != null && value.Length <= 32 &&
        (value.Length == 0 || Regex.IsMatch(value,
            @"\A[\p{L}\p{N}][\p{L}\p{N}\p{M} ._-]{0,31}\z",
            RegexOptions.CultureInvariant));

    internal static string FirstWord(string model)
    {
        if (string.IsNullOrWhiteSpace(model)) return "Satou";
        var parts = model.Trim().Split((char[]?)null,
            StringSplitOptions.RemoveEmptyEntries);
        return parts.Length == 0 ? "Satou" : parts[0];
    }

    internal string DisplayName(string model) =>
        NameMode == "custom" && CustomName.Length > 0 ? CustomName :
        NameMode == "full" ? (string.IsNullOrWhiteSpace(model) ? "Satou" : model.Trim()) :
        FirstWord(model);

    internal static string PathFor(string root) => Path.Combine(root, "workspace", "avatar", "dock-preferences.json");
    internal static DockPreferences Load(string? root)
    {
        if (root == null) return Default;
        try
        {
            var file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 4096 ||
                (File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0) return Default;
            var json = File.ReadAllText(file);
            using var parsed = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 4 });
            if (parsed.RootElement.ValueKind != JsonValueKind.Object) return Default;
            var fields = new System.Collections.Generic.HashSet<string>(StringComparer.Ordinal);
            foreach (var field in parsed.RootElement.EnumerateObject())
                if (!fields.Add(field.Name)) return Default;
            var value = JsonSerializer.Deserialize<DockPreferences>(json);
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

    // The renderer and portable tests share the same DPI + user-scale math.
    internal int Pixels(int units, int dpi) => Math.Max(1,
        (int)Math.Round(units * (double)Math.Clamp(dpi, 48, 768) * ScalePercent / 9600.0,
            MidpointRounding.AwayFromZero));

    internal static Point Home(Rectangle dock, Size avatar, Rectangle area)
    {
        int x = dock.Left + (dock.Width - avatar.Width) / 2;
        int y = dock.Top - avatar.Height - 6;
        return new Point(Math.Clamp(x, area.Left, Math.Max(area.Left, area.Right - avatar.Width)),
            Math.Clamp(y, area.Top, Math.Max(area.Top, area.Bottom - avatar.Height)));
    }
}
