using System;
using System.Collections.Generic;
using System.Drawing;
using System.Linq;
using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;

namespace Satou.Desktop;

/// <summary>
/// H39-NE1F13: presentation-only Markdown rendering in the existing
/// ChatPanel RichEdit. Tables become native bordered RTF cells, never HTML,
/// WebView, scripts, resource loads, model calls or new tool/UI authority.
/// ChatTurn keeps the complete original Markdown for Guided replay.
/// </summary>
internal static class ChatMarkdownRenderer
{
    internal sealed record PipeTable(string[] Headers, string[][] Rows, int NextLine);
    private static readonly Regex Divider = new(@"^:?-{3,}:?$", RegexOptions.Compiled);
    private static readonly Regex Heading = new(@"^\s{0,3}(#{1,6})\s+(.+)$", RegexOptions.Compiled | RegexOptions.Multiline);
    private static readonly Regex Fence = new(@"^\s{0,3}([\x60]{3,}|~{3,})", RegexOptions.Compiled);
    private static readonly Regex Inline = new(@"(\*\*[^*\r\n]+\*\*|(?<![\p{L}\p{N}_])__[^_\r\n]+__(?![\p{L}\p{N}_])|\*[^*\r\n]+\*|(?<![\p{L}\p{N}_])_[^_\r\n]+_(?![\p{L}\p{N}_])|\x60[^\x60\r\n]+\x60)", RegexOptions.Compiled);
    private static readonly Regex HtmlTag = new(@"</?(?:ul|ol|li|b|i|em|strong|p|span)(?:\s+[^<>]{0,120})?\s*/?>", RegexOptions.Compiled | RegexOptions.IgnoreCase);
    private static readonly Regex HtmlBreak = new(@"<\s*br\s*/?\s*>", RegexOptions.Compiled | RegexOptions.IgnoreCase);
    private static readonly Regex HtmlListItem = new(@"<\s*li\s*>", RegexOptions.Compiled | RegexOptions.IgnoreCase);
    private const int MaxRows = 80;
    private const int MaxChars = 12000;

    internal static bool HasRichMarkup(string text)
    {
        if (string.IsNullOrEmpty(text)) return false;
        return text.Contains("**", StringComparison.Ordinal) ||
            text.Contains("\x60\x60\x60", StringComparison.Ordinal) ||
            text.Contains("<br", StringComparison.OrdinalIgnoreCase) ||
            Heading.IsMatch(text) ||
            (text.Contains('|') && text.Contains("---", StringComparison.Ordinal));
    }

    /// <summary>
    /// A bounded, literal pipe scanner. Escaped pipes and inline-code pipes
    /// are NOT delimiters. No model-supplied HTML/RTF is interpreted.
    /// </summary>
    private static string[]? Cells(string input)
    {
        string value = input.Trim().TrimEnd('\r');
        if (value.StartsWith('|')) value = value[1..];
        if (value.EndsWith('|') && !value.EndsWith("\\|", StringComparison.Ordinal))
            value = value[..^1];
        var cells = new List<string>();
        var current = new StringBuilder();
        int count = 0, code = 0;
        for (int i = 0; i < value.Length; i++)
        {
            char c = value[i];
            if (c == '\\' && i + 1 < value.Length)
            {
                current.Append(c).Append(value[++i]);
                continue;
            }
            if (c == '\x60')
            {
                int j = i;
                while (j < value.Length && value[j] == '\x60') j++;
                int n = j - i;
                if (code == 0) code = n;
                else if (code == n) code = 0;
                current.Append(value, i, n);
                i = j - 1;
                continue;
            }
            if (c == '|' && code == 0)
            {
                cells.Add(current.ToString().Trim());
                current.Clear();
                count++;
            }
            else current.Append(c);
        }
        cells.Add(current.ToString().Trim());
        return count > 0 && cells.Count is >= 2 and <= 8 ? cells.ToArray() : null;
    }

    internal static PipeTable? ReadTable(IReadOnlyList<string> lines, int index)
    {
        if (index + 2 >= lines.Count) return null;
        var headers = Cells(lines[index]);
        var separator = Cells(lines[index + 1]);
        if (headers == null || separator == null ||
            headers.Length != separator.Length ||
            headers.Any(string.IsNullOrWhiteSpace) ||
            separator.Any(s => !Divider.IsMatch(s))) return null;
        var rows = new List<string[]>();
        int pos = index + 2;
        while (pos < lines.Count && rows.Count < MaxRows)
        {
            var row = Cells(lines[pos]);
            if (row == null || row.Length != headers.Length) break;
            rows.Add(row);
            pos++;
        }
        return rows.Count == 0 ? null : new PipeTable(headers, rows.ToArray(), pos);
    }

    private static string CleanHtml(string cell)
    {
        var value = HtmlBreak.Replace(cell, "; ");
        value = HtmlListItem.Replace(value, "; ");
        value = HtmlTag.Replace(value, "");
        return WebUtility.HtmlDecode(value).Trim().Trim(';', ' ');
    }

    private static string CleanCell(string cell)
    {
        var v = CleanHtml(cell);
        return Inline.Replace(v, m => m.Value.StartsWith("**") || m.Value.StartsWith("__")
            ? m.Value[2..^2] : m.Value[1..^1]);
    }

    private static string EscapeRtf(string text)
    {
        var sb = new StringBuilder(text.Length + 16);
        foreach (char c in text)
        {
            switch (c)
            {
                case '\\': sb.Append(@"\\"); break;
                case '{': sb.Append(@"\{"); break;
                case '}': sb.Append(@"\}"); break;
                case '\n': sb.Append(@"\line "); break;
                case '\r': break;
                default:
                    if (c > 127) sb.Append(@"\u").Append(unchecked((short)c)).Append('?');
                    else if (c is >= ' ' and <= '~') sb.Append(c);
                    break;
            }
        }
        return sb.ToString();
    }

    private static string RtfColor(Color color) =>
        $@"\red{color.R}\green{color.G}\blue{color.B};";

    /// <summary>
    /// Generate native RichEdit table RTF. Never concatenate unescaped model
    /// text into RTF commands. Four columns max; wider tables fall back to
    /// labelled rows to keep content legible at narrow chat widths.
    /// </summary>
    internal static string BuildTableRtf(PipeTable table, int widthTwips, Color textColor)
    {
        int cols = table.Headers.Length;
        if (cols is < 2 or > 4) throw new ArgumentException("Visual table must have 2–4 columns.");
        int total = Math.Clamp(widthTwips, 3000, 16000);
        var border = Color.FromArgb(150, 90, 132);
        var background = Color.FromArgb(47, 31, 51);
        var alternate = Color.FromArgb(37, 34, 47);
        var header = Color.FromArgb(78, 39, 69);
        var title = Color.FromArgb(255, 194, 219);
        var b = new StringBuilder();
        b.Append(@"{\rtf1\ansi\deff0{\fonttbl{\f0\fnil Segoe UI;}}");
        b.Append(@"{\colortbl;").Append(RtfColor(textColor))
            .Append(RtfColor(border)).Append(RtfColor(background))
            .Append(RtfColor(header)).Append(RtfColor(title))
            .Append(RtfColor(alternate)).Append('}');
        b.Append(@"\viewkind4\uc1\fs19 ");
        var rows = new List<string[]> { table.Headers };
        rows.AddRange(table.Rows);
        for (int ri = 0; ri < rows.Count; ri++)
        {
            b.Append(@"\pard\trowd\trgaph110\trleft0");
            int cumulative = 0;
            for (int col = 0; col < cols; col++)
            {
                int width = cols == 2 ? (col == 0 ? total * 36 / 100 : total * 64 / 100)
                    : total / cols;
                cumulative += width;
                if (col == cols - 1) cumulative = total;
                int fill = ri == 0 ? 4 : ri % 2 == 0 ? 6 : 3;
                b.Append(@"\clvertalc\clcbpat").Append(fill)
                    .Append(@"\clbrdrt\brdrs\brdrw10\brdrcf2")
                    .Append(@"\clbrdrl\brdrs\brdrw10\brdrcf2")
                    .Append(@"\clbrdrb\brdrs\brdrw10\brdrcf2")
                    .Append(@"\clbrdrr\brdrs\brdrw10\brdrcf2")
                    .Append(@"\cellx").Append(cumulative);
            }
            for (int col = 0; col < cols; col++)
            {
                b.Append(@"\pard\intbl\ql\li65\ri65\cf")
                    .Append(ri == 0 ? 5 : 1)
                    .Append(ri == 0 ? @"\b " : @"\b0 ")
                    .Append(EscapeRtf(CleanCell(rows[ri][col])))
                    .Append(@"\b0\cell ");
            }
            b.Append(@"\row ");
        }
        b.Append(@"\pard\par}");
        return b.ToString();
    }

    private static void TextSegment(RichTextBox box, string text, Color color, Font font)
    {
        box.SelectionStart = box.TextLength;
        box.SelectionLength = 0;
        box.SelectionColor = color;
        box.SelectionFont = font;
        box.SelectedText = text;
    }

    private static void RichLine(RichTextBox box, string content, Color color,
        Font regular, Font bold, Font italic, Font mono, bool code = false)
    {
        if (code)
        {
            TextSegment(box, content + Environment.NewLine, color, mono);
            return;
        }
        // Interpret a small safe Markdown subset in prose; no HTML renderer
        // or inline scripts. Unknown tags remain visible as literal text.
        content = CleanHtml(content);
        int pos = 0;
        foreach (Match match in Inline.Matches(content))
        {
            if (match.Index > pos) TextSegment(box, content[pos..match.Index], color, regular);
            string item = match.Value;
            Font style = item.StartsWith("**") || item.StartsWith("__") ? bold
                : item.StartsWith('\x60') ? mono : italic;
            int count = item.StartsWith("**") || item.StartsWith("__") ? 2 : 1;
            TextSegment(box, item[count..^count], color, style);
            pos = match.Index + match.Length;
        }
        if (pos < content.Length) TextSegment(box, content[pos..], color, regular);
        TextSegment(box, Environment.NewLine, color, regular);
    }

    internal static void Append(RichTextBox box, string markdown, Color color, Font body)
    {
        if (string.IsNullOrEmpty(markdown))
        {
            TextSegment(box, Environment.NewLine, color, body);
            return;
        }
        if (markdown.Length > MaxChars)
        {
            TextSegment(box, markdown + Environment.NewLine, color, body);
            return;
        }
        using var bold = new Font(body, FontStyle.Bold);
        using var italic = new Font(body, FontStyle.Italic);
        using var mono = new Font("Consolas", Math.Max(8f, body.Size - 1));
        using var heading = new Font(body.FontFamily,
            Math.Min(14.5f, body.Size + 1.5f), FontStyle.Bold);
        var lines = markdown.Split('\n');
        char fenceChar = '\0';
        int fenceCount = 0;
        for (int i = 0; i < lines.Length;)
        {
            var raw = lines[i].TrimEnd('\r');
            var fenced = Fence.Match(raw);
            if (fenceChar != '\0')
            {
                if (fenced.Success && fenced.Groups[1].Value[0] == fenceChar &&
                    fenced.Groups[1].Value.Length >= fenceCount &&
                    string.IsNullOrWhiteSpace(raw[fenced.Length..]))
                    fenceChar = '\0';
                else RichLine(box, raw, color, body, bold, italic, mono, code: true);
                i++;
                continue;
            }
            if (fenced.Success)
            {
                fenceChar = fenced.Groups[1].Value[0];
                fenceCount = fenced.Groups[1].Value.Length;
                i++;
                continue;
            }

            var table = ReadTable(lines, i);
            if (table != null)
            {
                if (table.Headers.Length <= 4)
                {
                    try
                    {
                        using var g = box.CreateGraphics();
                        int availablePixels = Math.Max(240, box.ClientSize.Width - 24);
                        int width = Math.Clamp((int)Math.Round(
                            availablePixels * 1440.0 / Math.Max(96f, g.DpiX)),
                            3000, 14000);
                        box.SelectionStart = box.TextLength;
                        box.SelectionLength = 0;
                        box.SelectedRtf = BuildTableRtf(table, width, color);
                        i = table.NextLine;
                        continue;
                    }
                    catch (ArgumentException)
                    {
                        // Native RichEdit rejection must not hide user data.
                    }
                }
                for (int row = 0; row < table.Rows.Length; row++)
                {
                    RichLine(box, "- " + CleanCell(table.Rows[row][0]),
                        color, body, bold, italic, mono);
                    for (int j = 1; j < table.Headers.Length; j++)
                        RichLine(box, "  " + CleanCell(table.Headers[j]) + ": "
                            + CleanCell(table.Rows[row][j]),
                            color, body, bold, italic, mono);
                }
                i = table.NextLine;
                continue;
            }

            var head = Heading.Match(raw);
            if (head.Success)
            {
                RichLine(box, head.Groups[2].Value,
                    color, heading, heading, italic, mono);
            }
            else
            {
                string line = raw.TrimStart();
                if (line.StartsWith("- ", StringComparison.Ordinal) ||
                    line.StartsWith("* ", StringComparison.Ordinal))
                    line = "• " + line[2..];
                RichLine(box, line, color, body, bold, italic, mono);
            }
            i++;
        }
    }
}
