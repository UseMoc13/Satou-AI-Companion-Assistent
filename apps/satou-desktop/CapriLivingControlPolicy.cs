using System;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

internal static class CapriLivingControlPolicy
{
    private static readonly Regex Pause = new(
        @"^(?:tolong\s+)?(?:diam|jangan\s+(?:bicara|berbicara|ngomong))(?:\s+(?:selama\s+)?([0-9]{1,5})\s*(detik|menit|jam))$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly Regex Delay = new(
        @"^(?:(?:kamu\s+)?(?:bisa|boleh)\s+)?(?:bicara|berbicara|ngomong)\s+(?:(?:lagi\s+(?:dalam|setelah)|dalam|setelah|lagi)\s+)([0-9]{1,5})\s*(detik|menit|jam)(?:\s+lagi)?$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly Regex DelaySuffix = new(
        @"^(?:(?:kamu\s+)?(?:bisa|boleh)\s+)?(?:bicara|berbicara|ngomong)\s+([0-9]{1,5})\s*(detik|menit|jam)\s+lagi$",
        RegexOptions.CultureInvariant | RegexOptions.Compiled);
    private static readonly string[] ResumePhrases =
    {
        "kamu bisa berbicara sekarang", "kamu boleh berbicara sekarang",
        "boleh berbicara sekarang", "bisa berbicara sekarang",
        "kamu bisa bicara sekarang", "boleh bicara sekarang",
        "kamu bisa berbicara lagi sekarang", "boleh berbicara lagi sekarang",
        "kamu bisa bicara lagi sekarang", "bicara sekarang", "mulai bicara sekarang", "lanjut bicara sekarang"
    };

    private static bool Duration(string raw, string unit, out int seconds)
    {
        seconds = 0;
        if (!int.TryParse(raw, NumberStyles.None, CultureInfo.InvariantCulture, out int amount) ||
            amount < 1) return false;
        long factor = unit switch { "detik" => 1, "menit" => 60, "jam" => 3600, _ => 0 };
        long total = amount * factor;
        if (factor == 0 || total < 1 || total > 86400) return false;
        seconds = (int)total;
        return true;
    }

    internal static bool ValidWire(string? wire)
    {
        if (wire == "living-resume" || wire == "living-status") return true;
        if (wire == null) return false;
        var parts = wire.Split(':');
        return parts.Length == 2 && (parts[0] is "living-pause" or "living-delay") &&
            int.TryParse(parts[1], NumberStyles.None, CultureInfo.InvariantCulture, out int seconds) &&
            seconds is >= 1 and <= 86400;
    }

    internal static bool TryParse(string? text, out string wire)
    {
        wire = "";
        if (string.IsNullOrWhiteSpace(text) || text.Length > 160) return false;
        string value = text.Trim().ToLowerInvariant();
        if (value.StartsWith("capri,", StringComparison.Ordinal)) value = value[6..].Trim();
        else if (value.StartsWith("capri ", StringComparison.Ordinal)) value = value[6..].Trim();
        else return false;
        value = value.TrimEnd('.', '!', '?').Trim();
        if (Array.IndexOf(ResumePhrases, value) >= 0)
        { wire = "living-resume"; return true; }
        var pause = Pause.Match(value);
        if (pause.Success && Duration(pause.Groups[1].Value, pause.Groups[2].Value, out int pauseSeconds))
        { wire = "living-pause:" + pauseSeconds.ToString(CultureInfo.InvariantCulture); return true; }
        var delay = Delay.Match(value);
        if (!delay.Success) delay = DelaySuffix.Match(value);
        if (delay.Success && Duration(delay.Groups[1].Value, delay.Groups[2].Value, out int delaySeconds))
        { wire = "living-delay:" + delaySeconds.ToString(CultureInfo.InvariantCulture); return true; }
        return false;
    }
}
