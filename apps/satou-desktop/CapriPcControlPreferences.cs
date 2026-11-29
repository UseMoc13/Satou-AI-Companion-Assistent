using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// H36-B1: local Capri PC control UI preferences, not tool authorization.
/// Session approval is never persisted; OFF is the default on every startup.
/// </summary>
internal sealed record CapriPcControlPreferences(
    bool Enabled = false,
    string ApprovalMode = "ask_first",
    bool PauseOnPointerMotion = true,
    string ResumeMode = "confirm")
{
    internal static CapriPcControlPreferences Default => new();

    internal bool Valid =>
        ApprovalMode is "ask_first" or "manual" &&
        PauseOnPointerMotion && ResumeMode == "confirm";

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "pc-control-preferences.json");

    private static bool UnsafeLink(string root, string file)
    {
        var workspace = Path.Combine(root, "workspace");
        var avatar = Path.Combine(workspace, "avatar");
        foreach (var path in new[] { root, workspace, avatar, file })
            if ((File.Exists(path) || Directory.Exists(path)) &&
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return true;
        return false;
    }

    internal static CapriPcControlPreferences Load(string? root)
    {
        if (string.IsNullOrEmpty(root)) return Default;
        try
        {
            var file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 2048 ||
                UnsafeLink(root, file)) return Default;
            var json = File.ReadAllText(file);
            using var document = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 3 });
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                return Default;
            var names = new HashSet<string>(StringComparer.Ordinal);
            foreach (var property in document.RootElement.EnumerateObject())
                if (!names.Add(property.Name)) return Default;
            var loaded = JsonSerializer.Deserialize<CapriPcControlPreferences>(json);
            return loaded is { Valid: true } ? loaded : Default;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
            or JsonException or ArgumentException or NotSupportedException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, CapriPcControlPreferences value)
    {
        if (string.IsNullOrEmpty(root) || !value.Valid) return false;
        string? temporary = null;
        try
        {
            var file = PathFor(root);
            if (UnsafeLink(root, file)) return false;
            Directory.CreateDirectory(Path.GetDirectoryName(file)!);
            temporary = Path.Combine(Path.GetDirectoryName(file)!,
                ".pc-control-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, JsonSerializer.Serialize(value));
            File.Move(temporary, file, overwrite: true);
            return true;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
            or ArgumentException or NotSupportedException)
        {
            return false;
        }
        finally
        {
            if (temporary != null)
            {
                try { File.Delete(temporary); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
            }
        }
    }
}
