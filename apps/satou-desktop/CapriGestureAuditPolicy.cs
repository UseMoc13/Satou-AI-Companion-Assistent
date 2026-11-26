using System;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

/// <summary>
/// G17 bounded decoder of one line from our owned LOCAL gesture process.
/// Never forwards raw stdout, hand landmarks, cursor positions or paths.
/// </summary>
internal static class CapriGestureAuditPolicy
{
    private static readonly Regex Audit = new(
        @"\A\[C16-G17\] input_audit move_denied=([0-9]{1,6}) " +
        @"readback_mismatch=([0-9]{1,6}) os_adjusted=([0-9]{1,6}) " +
        @"takeover=([0-9]{1,6}) scroll_attempted=([0-9]{1,6}) " +
        @"scroll_denied=([0-9]{1,6})\z",
        RegexOptions.CultureInvariant);

    internal static string? Summary(string? line)
    {
        if (line is null or { Length: > 192 }) return null;
        var found = Audit.Match(line);
        if (!found.Success) return null;
        // A compact status suffix; every field is an ASCII digit captured
        // from a fixed grammar. No arbitrary process text enters WinForms.
        return " | M!" + found.Groups[1].Value +
               " R!" + found.Groups[2].Value +
               " A" + found.Groups[3].Value +
               " T" + found.Groups[4].Value +
               " S!" + found.Groups[6].Value;
    }
}
