using System;
using System.Drawing;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

internal readonly record struct CapriFaceCaptionOptions(string Style, string Position,
    int Width, int Font, int Gap, int OffsetX)
{
    internal bool Enabled => Style is "text" or "square" or "round" or "video";
}

// Only the current spoken chunk is retained, never a transcript history.
// Owner voice.partial contains cumulative playback-start text.
internal sealed class CapriFaceCaptionPolicy
{
    private string? request;
    private int seen;
    internal string Text { get; private set; } = "";
    internal void Clear() { request = null; seen = 0; Text = ""; }
    internal void Note(string id, string cumulative)
    {
        if (id.Length is < 1 or > 128 || cumulative.Length > 24000) return;
        if (request != id) { request = id; seen = 0; Text = ""; }
        if (cumulative.Length <= seen) return;
        Text = Bounded(cumulative[seen..]);
        seen = cumulative.Length;
    }
    internal void Direct(string text)
    {
        request = null; seen = 0;
        Text = Bounded(text);
    }
    internal static string Bounded(string text)
    {
        // Plain text only; cap display and avoid splitting surrogate pairs.
        text = text.Trim();
        if (text.Length <= 320) return text;
        int cut = 319;
        if (char.IsHighSurrogate(text[cut-1])) cut--;
        return text[..cut] + "…";
    }
    // Width is measured by the caller with the actual render font. Wrap on
    // word boundaries when possible, otherwise on Unicode text elements.
    internal static string[] VideoLines(string text, float maxWidth, Func<string,float> measure)
    {
        text = Regex.Replace(Bounded(text), @"\s+", " ").Trim();
        if (text.Length == 0 || maxWidth <= 0) return Array.Empty<string>();
        var lines = new List<string>();
        while (text.Length > 0 && lines.Count < 4)
        {
            if (measure(text) <= maxWidth) { lines.Add(text); break; }
            int fit = 0, space = 0;
            foreach (int start in StringInfo.ParseCombiningCharacters(text))
            {
                if (start == 0) continue;
                if (measure(text[..start]) > maxWidth) break;
                fit = start;
                if (text[start] == ' ') space = start;
            }
            if (fit == 0) break;
            int cut = space > 0 ? space : fit;
            if (lines.Count == 3)
            {
                string last = text[..cut].TrimEnd();
                while (last.Length > 0 && measure(last + "…") > maxWidth)
                {
                    var elements = StringInfo.ParseCombiningCharacters(last);
                    last = last[..elements[^1]].TrimEnd();
                }
                if (measure(last + "…") <= maxWidth) lines.Add(last + "…");
                break;
            }
            lines.Add(text[..cut].TrimEnd());
            text = text[cut..].TrimStart();
        }
        return lines.ToArray();
    }

    internal static bool TryBounds(Rectangle work, Rectangle face, CapriFaceCaptionOptions options,
        int height, Rectangle avatar, Rectangle dock, out Rectangle bounds)
    {
        bounds = Rectangle.Empty;
        int width = Math.Min(options.Width, work.Width - 16);
        if (!options.Enabled || width < 80 || height < 1 || height > work.Height - 16) return false;
        int x = Math.Clamp(face.Left + (face.Width - width)/2 + options.OffsetX,
            work.Left + 8, work.Right - width - 8);
        int below = face.Bottom + options.Gap, above = face.Top - height - options.Gap;
        for (int i=0;i<2;i++)
        {
            int y = (options.Position == "below") == (i == 0) ? below : above;
            var r = new Rectangle(x,y,width,height);
            if (r.Top < work.Top+8 || r.Bottom > work.Bottom-8 ||
                r.IntersectsWith(face) || r.IntersectsWith(avatar) || r.IntersectsWith(dock)) continue;
            bounds = r; return true;
        }
        return false;
    }
}
