using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// UI-R2C: standalone local UI settings. This file contains no identity,
/// chat, speech, tool approvals, or personal data.
/// </summary>
internal sealed record RadialMenuPreferences(
    int OuterOpacityPercent = 78,
    int InnerOpacityPercent = 0,
    int BoxWidthPx = 252,
    int BoxHeightPx = 310)
{
    internal static RadialMenuPreferences Default => new();

    internal bool Valid =>
        OuterOpacityPercent is >= 0 and <= 100 &&
        InnerOpacityPercent is >= 0 and <= 100 &&
        BoxWidthPx is >= 220 and <= 400 &&
        BoxHeightPx is >= 240 and <= 480;

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "radial-menu-preferences.json");

    private static bool HasUnsafeLink(string root, string file)
    {
        var workspace = Path.Combine(root, "workspace");
        var avatar = Path.Combine(workspace, "avatar");
        foreach (var path in new[] { root, workspace, avatar, file })
        {
            if ((File.Exists(path) || Directory.Exists(path)) &&
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return true;
        }
        return false;
    }

    internal static RadialMenuPreferences Load(string? root)
    {
        if (root == null) return Default;
        try
        {
            var file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 4096 ||
                HasUnsafeLink(root, file)) return Default;
            var json = File.ReadAllText(file);
            using var doc = JsonDocument.Parse(json, new JsonDocumentOptions { MaxDepth = 3 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object) return Default;
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var field in doc.RootElement.EnumerateObject())
                if (!names.Add(field.Name)) return Default;
            var value = JsonSerializer.Deserialize<RadialMenuPreferences>(json);
            return value?.Valid == true ? value : Default;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
            or JsonException or ArgumentException or NotSupportedException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, RadialMenuPreferences value)
    {
        if (root == null || !value.Valid) return false;
        string? temp = null;
        try
        {
            var file = PathFor(root);
            if (HasUnsafeLink(root, file)) return false;
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            temp = Path.Combine(Path.GetDirectoryName(file)!,
                ".radial-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temp, JsonSerializer.Serialize(value));
            File.Move(temp, file, true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
            or ArgumentException or NotSupportedException)
        {
            return false;
        }
        finally
        {
            if (temp != null) try { File.Delete(temp); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
    }
}
