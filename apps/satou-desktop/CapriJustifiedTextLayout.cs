using System;
using System.Collections.Generic;
using System.Drawing;
using System.Globalization;
using System.Windows.Forms;

namespace Satou.Desktop;

// Word-level justification for the compact Capri speech bubble. WinForms
// TextRenderer has left/center/right alignment but no true justified option.
// The last line of each explicit paragraph is intentionally left aligned.
internal static class CapriJustifiedTextLayout
{
    internal readonly record struct Line(string Text, string[] Words, bool Justify);

    internal static IReadOnlyList<Line> Wrap(string? text, int width,
        Func<string, int> measure)
    {
        ArgumentNullException.ThrowIfNull(measure);
        var result = new List<Line>();
        if (string.IsNullOrEmpty(text)) return result;
        width = Math.Max(1, width);
        // GDI can report zero width for a standalone space; derive the
        // inter-word advance from a nonempty sample instead.
        int spaceWidth = Math.Max(1, measure("i i") - measure("ii"));
        string normalized = text.Replace("\r\n", "\n").Replace('\r', '\n');
        foreach (string paragraph in normalized.Split('\n'))
        {
            var words = paragraph.Split((char[]?)null,
                StringSplitOptions.RemoveEmptyEntries);
            if (words.Length == 0)
            {
                result.Add(new Line("", Array.Empty<string>(), false));
                continue;
            }
            var current = new List<string>();
            int currentWidth = 0;
            void Flush(bool justify)
            {
                if (current.Count == 0) return;
                result.Add(new Line(string.Join(" ", current),
                    current.ToArray(), justify && current.Count > 1));
                current.Clear();
                currentWidth = 0;
            }
            foreach (string word in words)
            {
                int wordWidth = Math.Max(0, measure(word));
                if (wordWidth > width)
                {
                    Flush(true);
                    // Break very long tokens (URLs, unspaced text) at Unicode
                    // text-element boundaries instead of leaking past the edge.
                    int[] boundaries = StringInfo.ParseCombiningCharacters(word);
                    int start = 0;
                    for (int i = 0; i < boundaries.Length; i++)
                    {
                        int end = i + 1 < boundaries.Length
                            ? boundaries[i + 1] : word.Length;
                        if (measure(word[start..end]) <= width) continue;
                        if (start == boundaries[i])
                        {
                            // A single glyph wider than the area: still move
                            // forward without spinning forever.
                            result.Add(new Line(word[start..end],
                                new[] { word[start..end] }, false));
                            start = end;
                        }
                        else
                        {
                            string part = word[start..boundaries[i]];
                            result.Add(new Line(part, new[] { part }, false));
                            start = boundaries[i];
                        }
                    }
                    if (start < word.Length)
                    {
                        string remainder = word[start..];
                        current.Add(remainder);
                        currentWidth = Math.Max(0, measure(remainder));
                    }
                    continue;
                }
                if (current.Count > 0 &&
                    currentWidth + spaceWidth + wordWidth > width)
                    Flush(true);
                currentWidth += (current.Count == 0 ? 0 : spaceWidth) + wordWidth;
                current.Add(word);
            }
            Flush(false);
        }
        return result;
    }

    internal static int MeasureHeight(string? text, int width, int lineHeight,
        Func<string, int> measure) =>
        Wrap(text, width, measure).Count * Math.Max(1, lineHeight);

    internal static void Draw(Graphics graphics, string? text, Font font,
        Color color, Rectangle bounds)
    {
        if (string.IsNullOrEmpty(text) || bounds.Width <= 0 || bounds.Height <= 0)
            return;
        const TextFormatFlags flags = TextFormatFlags.SingleLine |
            TextFormatFlags.NoPadding | TextFormatFlags.NoPrefix;
        int Measure(string word) => TextRenderer.MeasureText(graphics,
            word, font, new Size(10000, 1000), flags).Width;
        int lineHeight = Math.Max(1, TextRenderer.MeasureText(graphics,
            "Ag", font, new Size(10000, 1000), flags).Height);
        var lines = Wrap(text, bounds.Width, Measure);
        var state = graphics.Save();
        try
        {
            graphics.SetClip(bounds);
            int y = bounds.Top;
            foreach (var line in lines)
            {
                if (y + lineHeight > bounds.Bottom) break;
                if (line.Justify)
                {
                    var widths = new int[line.Words.Length];
                    int total = 0;
                    for (int i = 0; i < line.Words.Length; i++)
                    {
                        widths[i] = Math.Max(0, Measure(line.Words[i]));
                        total += widths[i];
                    }
                    if (total <= bounds.Width)
                    {
                        double gap = (double)(bounds.Width - total) /
                            (line.Words.Length - 1);
                        double x = bounds.Left;
                        for (int i = 0; i < line.Words.Length; i++)
                        {
                            TextRenderer.DrawText(graphics, line.Words[i], font,
                                new Point((int)Math.Round(x), y), color, flags);
                            x += widths[i] + gap;
                        }
                    }
                    else
                    {
                        TextRenderer.DrawText(graphics, line.Text, font,
                            new Point(bounds.Left, y), color, flags);
                    }
                }
                else
                {
                    TextRenderer.DrawText(graphics, line.Text, font,
                        new Point(bounds.Left, y), color, flags);
                }
                y += lineHeight;
            }
        }
        finally { graphics.Restore(state); }
    }
}
