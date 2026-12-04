using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

internal static class ChatChoices
{
    internal enum Tool { None, Calendar, Notes }

    internal sealed record Choice(string Label, string Text)
    {
        internal string FollowUp => $"Aku pilih opsi ini: {Text} Tolong lanjutkan dengan pilihan ini.";
        internal Tool OpenTool => Label.ToLowerInvariant().TrimEnd('.', ':') switch
        {
            "buat jadwal" or "buat acara" => Tool.Calendar,
            "buat catatan" or "tambah catatan" => Tool.Notes,
            _ => Tool.None,
        };
    }

    private static readonly Regex Numbered = new(@"^([1-9])\s*[.)]\s+(.+)$");
    private static readonly Regex Invitation = new(
        @"\b(?:saran|opsi|pilihan(?:nya)?|rekomendasi|beberapa ide|kita bisa mulai dengan|pilih salah satu|mana yang (?:kamu pilih|menarik|kamu mau)|which option|recommendations|here are (?:some |a few )?(?:ideas|options))\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex Instructions = new(
        @"\b(?:langkah-langkah|urutan langkah|petunjuk penggunaan|step by step|follow these steps)\b",
        RegexOptions.IgnoreCase | RegexOptions.CultureInvariant);
    private static readonly Regex Link = new(@"https?://|\]\(|\bwww\.", RegexOptions.IgnoreCase);

    internal static IReadOnlyList<Choice> FromAnswer(string answer)
    {
        if (answer.Length > 8000 || answer.Contains("```", StringComparison.Ordinal))
            return Array.Empty<Choice>();

        var lines = answer.Split('\n', StringSplitOptions.TrimEntries | StringSplitOptions.RemoveEmptyEntries);
        int first = Array.FindIndex(lines, line => Numbered.IsMatch(line));
        if (first < 0) return Array.Empty<Choice>();

        var options = new List<Choice>();
        var labels = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        int end = first;
        while (end < lines.Length)
        {
            var item = Numbered.Match(lines[end]);
            if (!item.Success) break;
            if (options.Count == 5 || item.Groups[1].Value[0] - '0' != options.Count + 1)
                return Array.Empty<Choice>();

            string raw = item.Groups[2].Value;
            string text = PlainText(raw);
            if (text.Length is < 3 or > 180 || text[0] is '/' or '!' or '>' ||
                text.Any(char.IsControl) || Link.IsMatch(raw))
                return Array.Empty<Choice>();

            int boldEnd = raw.StartsWith("**", StringComparison.Ordinal)
                ? raw.IndexOf("**", 2, StringComparison.Ordinal) : -1;
            var label = boldEnd > 2 ? PlainText(raw[2..boldEnd]).TrimEnd(':') : text;
            if (label.Length < 3 || label.Any(char.IsControl) || !labels.Add(label))
                return Array.Empty<Choice>();
            options.Add(new Choice(label.Length > 58 ? label[..57].TrimEnd() + "…" : label, text));
            end++;
        }

        var framing = string.Join(' ', lines.Take(first).Concat(lines.Skip(end)));
        return options.Count >= 2 && !lines.Skip(end).Any(Numbered.IsMatch) &&
            Invitation.IsMatch(framing) && !Instructions.IsMatch(framing)
            ? options : Array.Empty<Choice>();
    }

    private static string PlainText(string value) => value.Replace("**", "").Replace("*", "").Trim();
}
