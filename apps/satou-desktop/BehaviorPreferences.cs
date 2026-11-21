using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;

namespace Satou.Desktop;

// Local visual preferences only. Never stores user speech, prompts, identity,
// private memory, tool grants or inferred emotional characteristics.
internal sealed record BehaviorPreferences(
    bool EnableReactions = true,
    bool EnableClickReactions = true,
    bool EnableBlink = true)
{
    internal static BehaviorPreferences Default => new();

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "behavior-preferences.json");

    internal static BehaviorPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            var path = PathFor(root);
            if (!File.Exists(path) || new FileInfo(path).Length > 2048 ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return Default;
            var json = File.ReadAllText(path);
            using var doc = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 4 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object) return Default;
            var allowed = new HashSet<string>(StringComparer.Ordinal)
            {
                "EnableReactions", "EnableClickReactions", "EnableBlink"
            };
            foreach (var property in doc.RootElement.EnumerateObject())
            {
                if (!allowed.Remove(property.Name) || property.Value.ValueKind
                    is not (JsonValueKind.True or JsonValueKind.False))
                    return Default;
            }
            return JsonSerializer.Deserialize<BehaviorPreferences>(json) ?? Default;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException
                                   or JsonException or InvalidDataException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, BehaviorPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root)) return false;
        string? temporary = null;
        try
        {
            var path = PathFor(root);
            var workspace = Path.Combine(root, "workspace");
            var folder = Path.GetDirectoryName(path)!;
            foreach (var candidate in new[] { workspace, folder, path })
                if ((File.Exists(candidate) || Directory.Exists(candidate)) &&
                    (File.GetAttributes(candidate) & FileAttributes.ReparsePoint) != 0)
                    return false;
            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder, ".behavior-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, JsonSerializer.Serialize(value));
            File.Move(temporary, path, overwrite: true);
            return true;
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException)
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
