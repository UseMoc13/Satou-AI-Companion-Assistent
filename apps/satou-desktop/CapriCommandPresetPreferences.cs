using System;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Satou.Desktop;

internal sealed record CapriCommandPresetSlot(
    string Name = "",
    string Icon = "",
    string Command = "")
{
    public string IconFile { get; init; } = "";

    internal bool Configured => !string.IsNullOrWhiteSpace(Command);

    internal bool Valid =>
        Safe(Name, 32) && Safe(Icon, 8) && Safe(Command, 500) &&
        CapriCommandPresetIconCatalog.ValidAssetPath(IconFile);

    private static bool Safe(string? value, int maximum) =>
        value != null && value.Length <= maximum &&
        !value.Any(char.IsControl);
}

internal sealed record CapriCommandPresetPreferences(
    bool Expanded = false,
    CapriCommandPresetSlot[]? Slots = null)
{
    internal const int SlotCount = 12;

    internal static CapriCommandPresetPreferences Default =>
        new(false, Enumerable.Range(0, SlotCount)
            .Select(_ => new CapriCommandPresetSlot()).ToArray());

    internal bool Valid =>
        Slots is { Length: SlotCount } &&
        Slots.All(slot => slot != null && slot.Valid);

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-command-presets.json");

    internal static CapriCommandPresetPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 16 * 1024 ||
                IsReparsePoint(file)) return Default;

            string json = File.ReadAllText(file);
            using var document = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 8 });
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                return Default;

            var fields = new System.Collections.Generic.HashSet<string>(
                StringComparer.Ordinal);
            foreach (var field in document.RootElement.EnumerateObject())
                if (!fields.Add(field.Name)) return Default;

            var value = JsonSerializer.Deserialize<CapriCommandPresetPreferences>(json);
            return value?.Valid == true ? value : Default;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or JsonException or ArgumentException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, CapriCommandPresetPreferences value)
    {
        if (string.IsNullOrWhiteSpace(root) || !value.Valid) return false;
        string? temporary = null;
        try
        {
            string workspace = Path.Combine(root, "workspace");
            string folder = Path.Combine(workspace, "avatar");
            string file = PathFor(root);
            foreach (string path in new[] { workspace, folder, file })
                if ((File.Exists(path) || Directory.Exists(path)) &&
                    IsReparsePoint(path)) return false;

            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder,
                ".capri-presets-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, JsonSerializer.Serialize(value));
            File.Move(temporary, file, true);
            return true;
        }
        catch (Exception exception) when (exception is IOException or
            UnauthorizedAccessException or ArgumentException)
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

    private static bool IsReparsePoint(string path) =>
        (File.Exists(path) || Directory.Exists(path)) &&
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;
}
