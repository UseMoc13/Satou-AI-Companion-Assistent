using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Text.Json;

namespace Satou.Desktop;

/// <summary>
/// S11-C1 local-only visual preferences, kept under ignored workspace/avatar.
/// No speech transcript, memory, model names, keys, screen data, or tool permissions.
/// This class intentionally has no dependency on the AI backend.
/// </summary>
internal sealed record AvatarPreferences(
    int SchemaVersion,
    string Mode,
    int ChibiHeightPx,
    int FullHeightPx,
    string Anchor,
    int X,
    int Y,
    bool AlwaysOnTop,
    string MotionMode = "balanced", string PackId = "default")
{
    private const int MaxFileBytes = 4096;

    public static bool ValidPackId(string? id) => id != null &&
        System.Text.RegularExpressions.Regex.IsMatch(id, @"\A[a-z0-9][a-z0-9-]{0,39}\z",
            System.Text.RegularExpressions.RegexOptions.CultureInvariant) &&
        !System.Text.RegularExpressions.Regex.IsMatch(id, @"\A(?:con|prn|aux|nul|com[0-9]|lpt[0-9])\z");

    public static AvatarPreferences Default =>
        new(1, "chibi", 200, 450, "right", 0, 0, true);

    public static string FilePath(string projectRoot) =>
        Path.Combine(projectRoot, "workspace", "avatar", "preferences.json");

    public static AvatarPreferences Parse(string source)
    {
        using var document = JsonDocument.Parse(source, new JsonDocumentOptions {
            MaxDepth = 4,
            AllowTrailingCommas = false,
            CommentHandling = JsonCommentHandling.Disallow,
        });
        var root = document.RootElement;
        var allowed = new HashSet<string>(StringComparer.Ordinal) {
            "schema_version", "mode", "chibi_height_px", "full_height_px",
            "anchor", "x", "y", "always_on_top",
        };
        if (root.ValueKind != JsonValueKind.Object)
            throw new InvalidDataException("invalid_preferences");
        var seenPack = false;
        var packId = "default";
        var seenMotion = false;
        var motion = "balanced";
        foreach (var field in root.EnumerateObject())
        {
            if (field.Name == "pack_id")
            {
                if (seenPack || field.Value.ValueKind != JsonValueKind.String ||
                    !ValidPackId(field.Value.GetString()))
                    throw new InvalidDataException("invalid_pack_id");
                seenPack = true;
                packId = field.Value.GetString()!;
                continue;
            }
            if (field.Name == "motion_mode")
            {
                if (seenMotion || field.Value.ValueKind != JsonValueKind.String ||
                    !AnimationPolicy.IsValid(field.Value.GetString()))
                    throw new InvalidDataException("invalid_motion_mode");
                seenMotion = true;
                motion = field.Value.GetString()!;
                continue;
            }
            // Removing also rejects duplicate JSON properties.
            if (!allowed.Remove(field.Name))
                throw new InvalidDataException("unexpected_preferences_field");
        }
        if (allowed.Count != 0)
            throw new InvalidDataException("missing_preferences_field");

        int ReadInt(string name, int low, int high)
        {
            var field = root.GetProperty(name);
            if (field.ValueKind != JsonValueKind.Number ||
                !field.TryGetInt32(out int value) || value < low || value > high)
                throw new InvalidDataException("invalid_" + name);
            return value;
        }

        string ReadEnum(string name, string first, string second)
        {
            var field = root.GetProperty(name);
            if (field.ValueKind != JsonValueKind.String)
                throw new InvalidDataException("invalid_" + name);
            var value = field.GetString();
            if (value != first && value != second)
                throw new InvalidDataException("invalid_" + name);
            return value;
        }

        var version = ReadInt("schema_version", 1, 1);
        var mode = ReadEnum("mode", "chibi", "full");
        var chibiHeight = ReadInt("chibi_height_px", 80, 600);
        var fullHeight = ReadInt("full_height_px", 300, 900);
        var anchor = ReadEnum("anchor", "left", "right");
        var x = ReadInt("x", -100000, 100000);
        var y = ReadInt("y", -100000, 100000);
        var topmostField = root.GetProperty("always_on_top");
        if (topmostField.ValueKind is not
            (JsonValueKind.True or JsonValueKind.False))
            throw new InvalidDataException("invalid_always_on_top");

        return new AvatarPreferences(version, mode, chibiHeight,
            fullHeight, anchor, x, y, topmostField.GetBoolean(), motion, packId);
    }

    public static bool TryLoad(string? projectRoot, out AvatarPreferences preference)
    {
        preference = Default;
        if (string.IsNullOrWhiteSpace(projectRoot)) return false;
        try
        {
            var file = FilePath(projectRoot);
            if (!File.Exists(file)) return false;
            if ((File.GetAttributes(file) & FileAttributes.ReparsePoint) != 0)
                return false;
            var size = new FileInfo(file).Length;
            if (size < 2 || size > MaxFileBytes) return false;
            var loaded = Parse(File.ReadAllText(file));
            preference = loaded;
            return true;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
                                   or JsonException or ArgumentException
                                   or InvalidDataException)
        {
            return false;
        }
    }

    public static bool TrySave(string? projectRoot, AvatarPreferences value)
    {
        if (string.IsNullOrWhiteSpace(projectRoot)) return false;
        string? temporary = null;
        try
        {
            // Validate the exact schema before writing. Only visual preferences
            // can be persisted, not arbitrary GUI commands or private text.
            var data = JsonSerializer.Serialize(new {
                schema_version = value.SchemaVersion,
                mode = value.Mode,
                chibi_height_px = value.ChibiHeightPx,
                full_height_px = value.FullHeightPx,
                anchor = value.Anchor,
                x = value.X,
                y = value.Y,
                always_on_top = value.AlwaysOnTop,
                motion_mode = value.MotionMode,
                pack_id = value.PackId,
            });
            Parse(data);
            if (System.Text.Encoding.UTF8.GetByteCount(data) > MaxFileBytes)
                return false;
            var folder = Path.GetDirectoryName(FilePath(projectRoot))!;
            var workspace = Path.Combine(projectRoot, "workspace");
            if (IsLink(workspace) || IsLink(folder) || IsLink(FilePath(projectRoot)))
                return false;
            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder, "preferences-" +
                Guid.NewGuid().ToString("N") + ".tmp");
            File.WriteAllText(temporary, data);
            File.Move(temporary, FilePath(projectRoot), overwrite: true);
            return true;
        }
        catch (Exception exc) when (exc is IOException or UnauthorizedAccessException
                                   or JsonException or ArgumentException
                                   or InvalidDataException)
        {
            return false;
        }
        finally
        {
            if (temporary != null)
            {
                try { if (File.Exists(temporary)) File.Delete(temporary); }
                catch (IOException) { /* No effect on the voice process. */ }
                catch (UnauthorizedAccessException) { }
            }
        }
    }

    private static bool IsLink(string path) =>
        (File.Exists(path) || Directory.Exists(path)) &&
        (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;

    /// <summary>
    /// Recover gracefully from unplugged monitors, DPI/working-area changes,
    /// and stale negative desktop coordinates. No WinForms/OS dependency.
    /// </summary>
    public static Point ClampToScreens(Point saved, Size size,
                                       IReadOnlyList<Rectangle> workAreas)
    {
        if (workAreas.Count == 0) return saved;
        var proposed = new Rectangle(saved, size);
        var chosen = workAreas[0];
        long best = -1;
        foreach (var area in workAreas)
        {
            var intersection = Rectangle.Intersect(proposed, area);
            long overlap = (long)Math.Max(0, intersection.Width) *
                           Math.Max(0, intersection.Height);
            if (overlap > best)
            {
                chosen = area;
                best = overlap;
            }
        }

        if (best == 0)
        {
            // When an external monitor disappears, recover to primary
            // working area instead of hiding the avatar off-screen.
            chosen = workAreas[0];
        }
        int maxX = Math.Max(chosen.Left, chosen.Right - size.Width);
        int maxY = Math.Max(chosen.Top, chosen.Bottom - size.Height);
        return new Point(Math.Clamp(saved.X, chosen.Left, maxX),
                         Math.Clamp(saved.Y, chosen.Top, maxY));
    }
}
