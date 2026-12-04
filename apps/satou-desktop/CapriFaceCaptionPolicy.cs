using System;
using System.Drawing;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;

namespace Satou.Desktop;

internal readonly record struct CapriFaceCaptionOptions(string Style, string Position,
    int Width, int Font, int Gap, int OffsetX, int OffsetY = 0, string Align = "center", bool AutoExpression = false)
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
        int centerX = work.Left + (work.Width-width)/2;
        int centerY = work.Top + (work.Height-height)/2;
        int followX = face.Left + (face.Width-width)/2;
        int followY = face.Top + (face.Height-height)/2;
        int below = face.Bottom+options.Gap, above = face.Top-height-options.Gap;
        var anchors = options.Position switch {
            "below" => new[] {new Point(followX,below),new Point(followX,above)},
            "above" => new[] {new Point(followX,above),new Point(followX,below)},
            "left" => new[] {new Point(face.Left-width-options.Gap,followY),new Point(face.Right+options.Gap,followY)},
            "right" => new[] {new Point(face.Right+options.Gap,followY),new Point(face.Left-width-options.Gap,followY)},
            "bottom-center" => new[] {new Point(centerX,work.Bottom-height-8-options.Gap)},
            "top-center" => new[] {new Point(centerX,work.Top+8+options.Gap)},
            "free" => new[] {new Point(centerX,centerY)},
            _ => Array.Empty<Point>()
        };
        foreach(var anchor in anchors)
        {
            int x = Math.Clamp(anchor.X+options.OffsetX,work.Left+8,work.Right-width-8);
            int y = anchor.Y+options.OffsetY;
            if(options.Position is "free" or "bottom-center" or "top-center")
                y = Math.Clamp(y,work.Top+8,work.Bottom-height-8);
            var r = new Rectangle(x,y,width,height);
            if (r.Top < work.Top+8 || r.Bottom > work.Bottom-8 ||
                r.IntersectsWith(face) || r.IntersectsWith(avatar) || r.IntersectsWith(dock)) continue;
            bounds = r; return true;
        }
        return false;
    }

    internal static Point FreeOffset(Rectangle work, Rectangle target) =>
        new(Math.Clamp(target.Left-(work.Left+(work.Width-target.Width)/2),-4000,4000),
            Math.Clamp(target.Top-(work.Top+(work.Height-target.Height)/2),-4000,4000));

    internal static float LineX(int width,float lineWidth,string align) =>
        align == "left" ? 1 : align == "right" ? width-lineWidth-1 : (width-lineWidth)/2;
}

// Separate display lease for the exact locally requested fixed Head Pat cue.
// ACKs can arrive before voice.phase; never show an unacknowledged request.
internal sealed class CapriPatCaptionLease
{
    private string? id;
    private string text = "";
    private long until = -1;
    private bool started, speaking;
    internal void Clear() { id=null; text=""; until=-1; started=speaking=false; }
    internal void Request(string requestId,string phrase,long now)
    {
        Clear();
        if (requestId.Length!=36 || !requestId.StartsWith("pat-",StringComparison.Ordinal) ||
            string.IsNullOrWhiteSpace(phrase) || phrase.Length>120 || now<0) return;
        id=requestId; text=phrase; until=now+20000;
    }
    internal bool Ack(string requestId,string state,long now)
    {
        if (id==null || requestId!=id || now>=until) return false;
        switch(state)
        {
            case "started": started=true; return true;
            case "speaking":
                if (!speaking) until=now+12000;
                started=speaking=true; return true;
            case "done": case "cancelled": Clear(); return true;
            default: return false;
        }
    }
    internal bool Owned(long now) => id!=null && started && now<until;
    internal string VisibleText(long now,string phase) =>
        Owned(now) && speaking && phase=="speaking" ? text : "";
}
