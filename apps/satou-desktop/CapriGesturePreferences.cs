using System;
using System.IO;
using System.Text.Json;

namespace Satou.Desktop;

// Capri-only local tuning. Persisting settings NEVER starts the camera,
// grants a tool permission, or authorizes Windows input.
internal sealed record CapriGesturePreferences(
    string Speed = "balanced",
    int CursorSensitivity = 100,
    string Smoothing = "balanced",
    int ScrollSensitivity = 100,
    int ScrollUnits = 240,
    int ThumbDeadzonePercent = 100,
    bool LeftHoldEnabled = false,
    bool RightHoldEnabled = false,
    bool ScrollEnabled = true,
    int ThumbDeadzoneHeightPercent = 100,
    int SessionMinutes = 10,
    bool PreviewEnabled = true,
    int CursorLandmark = 8,
    int ActionRateWindowSeconds = 10)
{
    internal static readonly int[] CursorLandmarkChoices = { 8, 6, 5, 9 };
    internal static readonly int[] ActionRateWindowChoices = { 10, 15, 30 };
    internal static CapriGesturePreferences Default { get; } = new();

    internal bool Valid =>
        Speed is ("balanced" or "fast") &&
        CursorSensitivity is >= 70 and <= 150 &&
        Smoothing is ("smooth" or "balanced" or "responsive") &&
        ScrollSensitivity is >= 70 and <= 150 &&
        ScrollUnits is (120 or 240 or 360) &&
        ThumbDeadzonePercent is >= 10 and <= 200 &&
        ThumbDeadzoneHeightPercent is >= 10 and <= 200 &&
        SessionMinutes is (0 or 5 or 10 or 15 or 30 or 60) &&
        CursorLandmark is (8 or 6 or 5 or 9) &&
        ActionRateWindowSeconds is (10 or 15 or 30);

    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar",
                     "capri-gesture-preferences.json");

    internal static CapriGesturePreferences Load(string? root)
    {
        if (root == null) return Default;
        try
        {
            string path = PathFor(root);
            if (!File.Exists(path) || new FileInfo(path).Length > 4096 ||
                (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                return Default;
            string content = File.ReadAllText(path);
            using var doc = JsonDocument.Parse(content,
                new JsonDocumentOptions { MaxDepth = 3 });
            if (doc.RootElement.ValueKind != JsonValueKind.Object)
                return Default;
            var seen = new System.Collections.Generic.HashSet<string>(
                StringComparer.Ordinal);
            foreach (var item in doc.RootElement.EnumerateObject())
                if (!seen.Add(item.Name)) return Default;
            var value = JsonSerializer.Deserialize<CapriGesturePreferences>(content);
            // Legacy local JSON had only horizontal sizing. A missing height
            // must preserve the old geometry, not reset saved gesture tuning.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ThumbDeadzoneHeightPercent), out _))
                value = value with { ThumbDeadzoneHeightPercent = 100 };
            // .NET may deserialize missing positional fields as default(T):
            // 0 => manual unlimited session and false => HIDDEN camera.
            // NEVER silently upgrade an older saved preference into either.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(SessionMinutes), out _))
                value = value with { SessionMinutes = 10 };
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(PreviewEnabled), out _))
                value = value with { PreviewEnabled = true };
            // Older JSON lacks this field; missing positional int becomes 0.
            // Migrate in memory and preserve every other saved value.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(CursorLandmark), out _))
                value = value with { CursorLandmark = 8 };
            // G22.2: old JSON never had the action-window field. Default
            // to responsive 10s IN MEMORY; do not rewrite on Load.
            if (value is not null && !doc.RootElement.TryGetProperty(
                    nameof(ActionRateWindowSeconds), out _))
                value = value with { ActionRateWindowSeconds = 10 };
            return value?.Valid == true ? value : Default;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or JsonException or ArgumentException)
        {
            return Default;
        }
    }

    internal static bool Save(string? root, CapriGesturePreferences value)
    {
        if (root == null || value == null || !value.Valid) return false;
        string? tmp = null;
        try
        {
            string directory = Path.Combine(root, "workspace", "avatar");
            string path = PathFor(root);
            foreach (string candidate in new[] {
                         root, Path.Combine(root, "workspace"),
                         directory, path })
                if ((File.Exists(candidate) || Directory.Exists(candidate)) &&
                    (File.GetAttributes(candidate) & FileAttributes.ReparsePoint) != 0)
                    return false;
            Directory.CreateDirectory(directory);
            tmp = Path.Combine(directory,
                ".capri-gesture-" + Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(tmp, JsonSerializer.Serialize(value));
            File.Move(tmp, path, true);
            return true;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException
                                   or ArgumentException)
        {
            return false;
        }
        finally
        {
            if (tmp != null)
                try { File.Delete(tmp); }
                catch (IOException) { }
                catch (UnauthorizedAccessException) { }
        }
    }
}
