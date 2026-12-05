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

internal sealed record CapriCommandPresetLayout(
    string Id = "",
    string Name = "",
    CapriCommandPresetSlot[]? Slots = null)
{
    internal bool Valid
    {
        get
        {
            var slots = Slots;
            return Guid.TryParseExact(Id, "N", out _) &&
                !string.IsNullOrWhiteSpace(Name) &&
                Name.Trim().Length == Name.Length &&
                Safe(Name, 32) &&
                slots is { Length: CapriCommandPresetPreferences.SlotCount } &&
                slots.All(slot => slot != null && slot.Valid);
        }
    }

    internal static CapriCommandPresetLayout Create(string name) =>
        new(Guid.NewGuid().ToString("N"), name,
            CapriCommandPresetPreferences.EmptySlots());

    private static bool Safe(string? value, int maximum) =>
        value != null && value.Length <= maximum &&
        !value.Any(char.IsControl);
}

internal sealed record CapriCommandPresetPreferences(
    bool Expanded = false,
    CapriCommandPresetSlot[]? Slots = null,
    CapriCommandPresetLayout[]? Layouts = null,
    string ActiveLayoutId = "")
{
    internal const int SlotCount = 12;
    internal const int MaxLayouts = 20;
    private const string DefaultLayoutId = "00000000000000000000000000000001";

    internal static CapriCommandPresetPreferences Default =>
        new(false, null, new[] {
            new CapriCommandPresetLayout(DefaultLayoutId, "Main", EmptySlots())
        }, DefaultLayoutId);

    internal static CapriCommandPresetSlot[] EmptySlots() =>
        Enumerable.Range(0, SlotCount)
            .Select(_ => new CapriCommandPresetSlot()).ToArray();

    internal CapriCommandPresetLayout ActiveLayout
    {
        get
        {
            var layouts = Layouts;
            return layouts?.FirstOrDefault(layout =>
                string.Equals(layout.Id, ActiveLayoutId, StringComparison.Ordinal)) ??
                layouts?.FirstOrDefault() ??
                new CapriCommandPresetLayout(DefaultLayoutId, "Main", EmptySlots());
        }
    }

    internal CapriCommandPresetSlot[] ActiveSlots =>
        ActiveLayout.Slots ?? EmptySlots();

    internal bool Valid
    {
        get
        {
            var layouts = Layouts;
            return Slots == null &&
                layouts is { Length: > 0 } &&
                layouts.Length <= MaxLayouts &&
                layouts.All(layout => layout != null && layout.Valid) &&
                layouts.Select(layout => layout.Id)
                    .Distinct(StringComparer.Ordinal).Count() == layouts.Length &&
                layouts.Select(layout => layout.Name)
                    .Distinct(StringComparer.OrdinalIgnoreCase).Count() == layouts.Length &&
                layouts.Any(layout => string.Equals(
                    layout.Id, ActiveLayoutId, StringComparison.Ordinal));
        }
    }

    internal CapriCommandPresetPreferences WithActiveSlots(
        CapriCommandPresetSlot[] slots)
    {
        if (!Valid || slots is not { Length: SlotCount } ||
            !slots.All(slot => slot != null && slot.Valid))
            return this;

        return this with {
            Slots = null,
            Layouts = Layouts!.Select(layout =>
                string.Equals(layout.Id, ActiveLayoutId, StringComparison.Ordinal)
                    ? layout with { Slots = slots.ToArray() }
                    : layout).ToArray()
        };
    }

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-command-presets.json");

    internal static CapriCommandPresetPreferences Load(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return Default;
        try
        {
            string file = PathFor(root);
            if (!File.Exists(file) || new FileInfo(file).Length > 2 * 1024 * 1024 ||
                IsReparsePoint(file)) return Default;

            string json = File.ReadAllText(file);
            using var document = JsonDocument.Parse(json,
                new JsonDocumentOptions { MaxDepth = 12 });
            if (document.RootElement.ValueKind != JsonValueKind.Object)
                return Default;

            var fields = new System.Collections.Generic.HashSet<string>(
                StringComparer.Ordinal);
            foreach (var field in document.RootElement.EnumerateObject())
                if (!fields.Add(field.Name)) return Default;

            var value = JsonSerializer.Deserialize<CapriCommandPresetPreferences>(json);
            if (value == null) return Default;

            // Migrate the original one-page file without changing any of its
            // twelve slots. The new format stores every page independently.
            if (value.Layouts == null)
            {
                if (value.Slots is { Length: SlotCount } legacySlots &&
                    legacySlots.All(slot => slot != null && slot.Valid))
                {
                    return new CapriCommandPresetPreferences(
                        value.Expanded,
                        null,
                        new[] {
                            new CapriCommandPresetLayout(
                                DefaultLayoutId, "Main", legacySlots.ToArray())
                        },
                        DefaultLayoutId);
                }
                return Default;
            }

            return value.Valid ? value : Default;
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
