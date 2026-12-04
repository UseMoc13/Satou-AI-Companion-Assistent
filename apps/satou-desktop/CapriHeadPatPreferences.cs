using System;
using System.IO;
using System.Text;

namespace Satou.Desktop;

// A local visual preference only, separate from voice/tool permissions.
internal static class CapriHeadPatPreferences
{
    internal static string PathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-headpat-v1.txt");

    internal static bool SafePath(string path)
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

    internal static bool Save(string? root, bool enabled) =>
        !string.IsNullOrWhiteSpace(root) && SaveText(PathFor(root), enabled ? "true" : "false");

    internal static string TuningPathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-headpat-tuning-v1.txt");

    internal static CapriHeadPatTuning ParseTuning(string text)
    {
        var values = text.Split(',');
        if (values.Length is not (4 or 10) ||
            !int.TryParse(values[0], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out int duration) ||
            !int.TryParse(values[1], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out int squash) ||
            !int.TryParse(values[2], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out int interval) ||
            values[3] is not ("0" or "1")) return CapriHeadPatTuning.Default;
        var result = new CapriHeadPatTuning(duration, squash, interval, values[3] == "1");
        if (values.Length == 10)
        {
            if (!int.TryParse(values[4], System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int size) ||
                !int.TryParse(values[5], System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int x) ||
                !int.TryParse(values[6], System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int y) ||
                !int.TryParse(values[7], System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out int speed) ||
                values[8] is not ("0" or "1") || values[9] is not ("0" or "1")) return CapriHeadPatTuning.Default;
            result = result with { GifSize = size, GifX = x, GifY = y, GifSpeed = speed,
                GifFlip = values[8] == "1", Rub = values[9] == "1" };
        }
        return result.Valid ? result : CapriHeadPatTuning.Default;
    }

    internal static string FormatTuning(CapriHeadPatTuning tuning) =>
        FormattableString.Invariant($"{tuning.DurationMs},{tuning.SquashPercent},{tuning.IntervalMs},{(tuning.HandGif ? 1 : 0)},{tuning.GifSize},{tuning.GifX},{tuning.GifY},{tuning.GifSpeed},{(tuning.GifFlip ? 1 : 0)},{(tuning.Rub ? 1 : 0)}");

    internal static CapriHeadPatTuning LoadTuning(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return CapriHeadPatTuning.Default;
        try
        {
            var path = TuningPathFor(root);
            if (!SafePath(path)) return CapriHeadPatTuning.Default;
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length is < 1 or > 80) return CapriHeadPatTuning.Default;
            var bytes = new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return ParseTuning(Encoding.ASCII.GetString(bytes));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return CapriHeadPatTuning.Default; }
    }

    internal static bool SaveTuning(string? root, CapriHeadPatTuning tuning) =>
        !string.IsNullOrWhiteSpace(root) && tuning.Valid &&
        SaveText(TuningPathFor(root), FormatTuning(tuning));

    internal static string TolerancePathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-headpat-tolerance-v1.txt");

    internal static CapriHeadPatToleranceSettings ParseTolerance(string text)
    {
        var parts = text.Split(',');
        if (parts.Length != 4 || parts[0] is not ("0" or "1") ||
            !int.TryParse(parts[1], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out int limit) ||
            !int.TryParse(parts[2], System.Globalization.NumberStyles.None, System.Globalization.CultureInfo.InvariantCulture, out int seconds) ||
            parts[3] is not ("0" or "1")) return CapriHeadPatToleranceSettings.Default;
        var result = new CapriHeadPatToleranceSettings(parts[0] == "1", limit, seconds, parts[3] == "1");
        return result.Valid ? result : CapriHeadPatToleranceSettings.Default;
    }
    internal static string FormatTolerance(CapriHeadPatToleranceSettings settings) =>
        FormattableString.Invariant($"{(settings.Enabled ? 1 : 0)},{settings.Limit},{settings.RecoverySeconds},{(settings.Teleport ? 1 : 0)}");
    internal static CapriHeadPatToleranceSettings LoadTolerance(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return CapriHeadPatToleranceSettings.Default;
        try
        {
            var path = TolerancePathFor(root);
            if (!SafePath(path)) return CapriHeadPatToleranceSettings.Default;
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length is < 1 or > 32) return CapriHeadPatToleranceSettings.Default;
            var bytes = new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            return ParseTolerance(Encoding.ASCII.GetString(bytes));
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return CapriHeadPatToleranceSettings.Default; }
    }
    internal static bool SaveTolerance(string? root, CapriHeadPatToleranceSettings settings) =>
        !string.IsNullOrWhiteSpace(root) && settings.Valid && SaveText(TolerancePathFor(root), FormatTolerance(settings));

    internal static bool ValidVoiceMode(string mode) => mode is "off" or "reject" or "all";
    internal static string VoicePathFor(string root) =>
        Path.Combine(root, "workspace", "avatar", "capri-headpat-voice-v1.txt");
    internal static string LoadVoiceMode(string? root)
    {
        if (string.IsNullOrWhiteSpace(root)) return "off";
        try
        {
            var path = VoicePathFor(root);
            if (!SafePath(path)) return "off";
            using var stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read);
            if (stream.Length is < 3 or > 6) return "off";
            var bytes = new byte[(int)stream.Length];
            stream.ReadExactly(bytes);
            string value = Encoding.ASCII.GetString(bytes);
            return ValidVoiceMode(value) ? value : "off";
        }
        catch (Exception ex) when (ex is IOException or UnauthorizedAccessException or ArgumentException or NotSupportedException)
        { return "off"; }
    }
    internal static bool SaveVoiceMode(string? root, string mode) =>
        !string.IsNullOrWhiteSpace(root) && ValidVoiceMode(mode) && SaveText(VoicePathFor(root), mode);

    internal static bool SaveText(string path, string value)
    {
        string? temporary = null;
        try
        {
            if (!SafePath(path)) return false;
            var folder = Path.GetDirectoryName(path)!;
            Directory.CreateDirectory(folder);
            temporary = Path.Combine(folder, ".headpat-" + Guid.NewGuid().ToString("N") + ".tmp");
            using (var stream = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                stream.Write(Encoding.ASCII.GetBytes(value));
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
