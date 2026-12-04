using System;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;

namespace Satou.Desktop;

internal static class CalendarDraft
{
    internal static string Build(string title, DateTime localStart, int minutes, TimeZoneInfo zone)
    {
        title = title.Trim();
        if (title.Length is < 1 or > 120 || title.Any(char.IsControl) || minutes is < 5 or > 1440)
            throw new ArgumentException("Isi judul dan durasi acara yang valid.");
        if (zone.IsInvalidTime(localStart) || zone.IsAmbiguousTime(localStart))
            throw new ArgumentException("Jam lokal ini berubah karena zona waktu. Pilih jam lain.");

        var start = TimeZoneInfo.ConvertTimeToUtc(localStart, zone);
        string Stamp(DateTime value) => value.ToString("yyyyMMdd'T'HHmmss'Z'", CultureInfo.InvariantCulture);
        string summary = title.Replace("\\", "\\\\").Replace(",", "\\,").Replace(";", "\\;");
        return string.Join("\r\n", new[] {
            "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Satou//Calendar Draft//ID",
            "BEGIN:VEVENT", $"UID:{Guid.NewGuid():N}@satou.local", "DTSTAMP:" + Stamp(DateTime.UtcNow),
            "DTSTART:" + Stamp(start), "DTEND:" + Stamp(start.AddMinutes(minutes)),
            FoldLine("SUMMARY:" + summary), "END:VEVENT", "END:VCALENDAR", "",
        });
    }

    internal static void SaveNew(string path, string draft)
    {
        if (!string.Equals(Path.GetExtension(path), ".ics", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Gunakan ekstensi .ics.");
        string directory = Path.GetDirectoryName(Path.GetFullPath(path))!;
        string tempPath = Path.Combine(directory, $".satou-{Guid.NewGuid():N}.tmp");
        bool created = false;
        try
        {
            using (var stream = new FileStream(tempPath, FileMode.CreateNew, FileAccess.Write))
            {
                created = true;
                stream.Write(Encoding.UTF8.GetBytes(draft));
            }
            File.Move(tempPath, path);
            created = false;
        }
        finally
        {
            if (created) File.Delete(tempPath);
        }
    }

    private static string FoldLine(string line)
    {
        var folded = new StringBuilder();
        int bytes = 0;
        foreach (var rune in line.EnumerateRunes())
        {
            if (bytes + rune.Utf8SequenceLength > 75)
            {
                folded.Append("\r\n ");
                bytes = 1;
            }
            folded.Append(rune.ToString());
            bytes += rune.Utf8SequenceLength;
        }
        return folded.ToString();
    }
}
