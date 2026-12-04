using System;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>Pure exact owner-chat classification; never grants camera/input/mic consent.</summary>
internal static class CapriCapabilityIntentPolicy
{
    private static readonly Regex Address = new(
        @"^capri(?:\s*[,!:]\s*|\s+)(?:(?:tolong|coba)\s+)?(?<command>[^\r\n]+)$",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);

    internal static string? GestureAction(string? text)
    {
        if (string.IsNullOrWhiteSpace(text) || text.Length > 120) return null;
        foreach (char c in text)
            if (char.IsControl(c)) return null;
        string trimmed = text.Trim();
        if (trimmed.EndsWith("?", StringComparison.Ordinal)) return null;
        var match = Address.Match(trimmed);
        if (!match.Success) return null;
        string command = match.Groups["command"].Value.Trim().TrimEnd('.', '!').Trim().ToLowerInvariant();
        command = Regex.Replace(command, @"\s+", " ");
        return command switch
        {
            "start gesture" or "mulai gesture" or "aktifkan gesture" or
            "nyalakan gesture" or "mulai hand tracking" => "start",
            "stop gesture" or "hentikan gesture" or "matikan gesture" or
            "nonaktifkan gesture" => "stop",
            "status gesture" or "cek status gesture" => "status",
            _ => null
        };
    }
}
