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
    // The previous 24px padding left too much blank space under short text.
    // Leave 10px above the text and ~2px after the measured line box.
    internal const int VerticalPadding = 12;
    internal const int ExpandRowHeight = 18;
    // Small connected corner tab: 18px below the body and 6px overlapping it.
    internal const int FooterHeight = 18;

    internal readonly record struct Fit(Size Size, string Text, bool Overflow);

    // A tab is attached iff it crosses the bubble body's bottom edge.
    // Keeping the geometry pure makes the click region smoke-testable.
    internal static Rectangle ConnectedExpandTab(Size window, int sideTailInset,
        int bottomTailInset = 0)
    {
        if (window.Width < 50 || window.Height <= FooterHeight)
            return Rectangle.Empty;
        // When tail points DOWN, the visible right-hand body edge ends
        // above the triangular tail. Anchor to that painted edge, not the
        // reserved tail-tip rectangle (which left an 8px visual gap in C5.5).
        int bodyBottom = window.Height - FooterHeight -
            Math.Max(0, bottomTailInset);
        const int overlap = 6, tabWidth = 26;
        int x = Math.Max(0, window.Width - 28 - Math.Max(0, sideTailInset));
        int y = Math.Max(0, bodyBottom - overlap);
        return new Rectangle(x, y, Math.Min(tabWidth, window.Width - x),
            Math.Min(window.Height - y, FooterHeight + overlap));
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
