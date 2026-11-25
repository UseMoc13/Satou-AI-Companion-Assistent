using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure, source-independent layout and truncation contract. UI text measurement
// is injected so smoke tests do not need a native GDI window.
internal static class CapriAnswerBubblePolicy
{
    internal const int MinWidth = 168;
    internal const int MaxWidth = 250;
    internal const int MinHeight = 58;
    internal const int MaxHeight = 132;
    internal const int TailHeight = 14;
    internal const int HorizontalPadding = 24;
    internal const int VerticalPadding = 24;
    internal const int ExpandRowHeight = 18;
    internal const int FooterHeight = 28; // Expand sits below the body, beside its tail.

    internal readonly record struct Fit(Size Size, string Text, bool Overflow);

    // A tab is attached iff it crosses the bubble body's bottom edge.
    // Keeping the geometry pure makes the click region smoke-testable.
    internal static Rectangle ConnectedExpandTab(Size window, int sideTailInset)
    {
        if (window.Width < 50 || window.Height <= FooterHeight)
            return Rectangle.Empty;
        int bodyBottom = window.Height - FooterHeight;
        int x = Math.Max(0, window.Width - 40 - Math.Max(0, sideTailInset));
        int y = Math.Max(0, bodyBottom - 7);
        return new Rectangle(x, y, Math.Min(36, window.Width - x),
            Math.Min(window.Height - y, FooterHeight + 7));
    }

    // Show only the most recently produced paragraph. Keep complete text in
    // ChatPanel: this is a presentation-only projection, not history pruning.
    internal static string LatestParagraph(string? source)
    {
        if (string.IsNullOrWhiteSpace(source)) return "";
        string text = source.Replace("\r\n", "\n").Replace('\r', '\n').TrimEnd();
        int separator = text.LastIndexOf("\n\n", StringComparison.Ordinal);
        return (separator < 0 ? text : text[(separator + 2)..]).Trim();
    }

    internal static Fit Measure(string source, Func<string, int, int> measureHeight,
        bool latestDuringStream = false, int minWidth = MinWidth,
        int maxWidth = MaxWidth, int minHeight = MinHeight,
        int maxHeight = MaxHeight, bool expanded = false)
    {
        source ??= "";
        source = source.Length > 5000 ? source[..5000] : source;
        minWidth = Math.Clamp(minWidth, 140, expanded ? 680 : 220);
        maxWidth = Math.Clamp(maxWidth, Math.Max(200, minWidth), expanded ? 680 : 380);
        minHeight = Math.Clamp(minHeight, 52, 90);
        maxHeight = Math.Clamp(maxHeight, Math.Max(100, minHeight), expanded ? 520 : 200);
        // Always include MaxWidth even though the 14px increments do not
        // divide the full width range evenly (168, 182, ..., 238, 250).
        for (int width = minWidth; ; width = Math.Min(maxWidth, width + 14))
        {
            int available = width - HorizontalPadding;
            int height = measureHeight(source, available);
            if (height <= maxHeight - TailHeight - VerticalPadding)
                return new Fit(
                    new Size(width, Math.Clamp(height + VerticalPadding +
                        TailHeight, minHeight, maxHeight)), source, false);
            if (width == maxWidth) break;
        }

        int visibleHeight = maxHeight - TailHeight - VerticalPadding -
            ExpandRowHeight;
        int min = 0, max = source.Length;
        while (min < max)
        {
            int middle = (min + max + 1) / 2;
            string fragment = Fragment(source, middle, latestDuringStream);
            if (measureHeight(fragment, maxWidth - HorizontalPadding) <=
                visibleHeight) min = middle;
            else max = middle - 1;
        }
        return new Fit(new Size(maxWidth, maxHeight),
            Fragment(source, min, latestDuringStream), true);
    }

    private static string Fragment(string text, int count, bool latest)
    {
        count = Math.Clamp(count, 0, text.Length);
        if (count == 0) return "…";
        if (count == text.Length) return text;
        return latest ? "…" + text[^count..] : text[..count] + "…";
    }
}
