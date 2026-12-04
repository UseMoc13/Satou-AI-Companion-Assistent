using System;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

// The typed request can suggest fields for a local editor. Saving is a separate UI action.
internal sealed record CalendarRequest(string Title, DateOnly? Day, TimeOnly? Time)
{
    private static readonly Regex Command = new(
        @"^(?:(?:tolong|bisa(?:kah)?|boleh(?:kah)?|mohon|coba|kamu)\s+){0,3}buat(?:kan)?\s+(?:saja\s+)?(?:jadwal|acara)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex NumericDay = new(@"\b[0-9]{1,2}[/.-][0-9]{1,2}[/.-][0-9]{4}\b");
    private static readonly Regex RelativeDay = new(@"\b(?:hari\s+ini|besok|lusa)\b", RegexOptions.IgnoreCase);
    private static readonly Regex Clock = new(
        @"\b(?:jam|pukul)\s+(?<hour>[0-9]{1,2})(?:[.:](?<minute>[0-9]{2}))?(?![.:][0-9])\b(?:\s+(?<part>pagi|siang|sore|malam)\b)?",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex DateWords = new(
        @"\bhari\s+(?:senin|selasa|rabu|kamis|jumat|sabtu|minggu)\b",
        RegexOptions.IgnoreCase);
    private static readonly Regex LocalTimeOverride = new(@"\b(?:WIB|WITA|WIT|UTC|GMT)\b", RegexOptions.IgnoreCase);
    private static readonly Regex LeadIn = new(@"^(?:(?:untuk|pada|hari|saya|aku)\b\s*)+", RegexOptions.IgnoreCase);

    internal bool IsShortcut { get; init; }

    internal static CalendarRequest? FromText(string question, DateOnly today)
    {
        if (question.Length > 500 || question.Contains('\n') || question.Contains('\r')) return null;
        question = question.Trim();
        var command = Command.Match(question);
        if (!command.Success) return null;
        string details = question[command.Length..].Trim(' ', ',', '.', '?', '!', ':');
        if (details.Length == 0) return new CalendarRequest("", null, null) { IsShortcut = true };
        if (details.StartsWith('"') || details.StartsWith('“')) return null;

        var dates = NumericDay.Matches(details);
        var relativeDays = RelativeDay.Matches(details);
        var times = Clock.Matches(details);
        if (dates.Count + relativeDays.Count + times.Count == 0) return null;
        if (dates.Count > 1 || relativeDays.Count > 1 || times.Count > 1)
            return new CalendarRequest("", null, null);

        DateOnly? day = null;
        if (dates.Count == 1 && DateOnly.TryParseExact(dates[0].Value.Replace('-', '/').Replace('.', '/'),
            "d/M/yyyy", CultureInfo.InvariantCulture, DateTimeStyles.None, out var parsedDay)
            && parsedDay.Year is >= 1900 and <= 2099)
            day = parsedDay;
        else if (dates.Count == 0 && relativeDays.Count == 1)
            day = today.AddDays(relativeDays[0].Value.ToLowerInvariant() switch { "besok" => 1, "lusa" => 2, _ => 0 });

        var time = times.Count == 1 && !LocalTimeOverride.IsMatch(details) ? ReadTime(times[0]) : null;
        string title = Clock.Replace(details, " ");
        title = NumericDay.Replace(title, " ");
        title = RelativeDay.Replace(title, " ");
        title = DateWords.Replace(title, " ");
        title = LeadIn.Replace(Regex.Replace(title, @"\s+", " ").Trim(' ', ','), "").Trim(' ', ',');
        return new CalendarRequest(title.Length is > 0 and <= 120
            ? char.ToUpper(title[0], CultureInfo.CurrentCulture) + title[1..] : "", day, time);
    }

    private static TimeOnly? ReadTime(Match match)
    {
        int hour = int.Parse(match.Groups["hour"].Value, CultureInfo.InvariantCulture);
        int minute = match.Groups["minute"].Success
            ? int.Parse(match.Groups["minute"].Value, CultureInfo.InvariantCulture) : 0;
        string part = match.Groups["part"].Value.ToLowerInvariant();
        if (minute > 59 || hour > 23 || (part.Length > 0 && hour is < 1 or > 12)) return null;
        if (part == "malam" && hour == 12) hour = 0;
        if (part is "siang" or "sore" or "malam" && hour is >= 1 and < 12) hour += 12;
        return new TimeOnly(hour, minute);
    }
}
