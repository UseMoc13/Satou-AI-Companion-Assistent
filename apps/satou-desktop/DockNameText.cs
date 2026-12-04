using System;
using System.Globalization;

namespace Satou.Desktop;

// Render each grapheme as one stacked line; a combining accent is not
// separated from the base letter.
internal static class DockNameText
{
    internal static string[] StackedGlyphs(string? text, int maxGlyphs)
    {
        if (string.IsNullOrEmpty(text) || maxGlyphs < 1)
            return Array.Empty<string>();
        var indexes = StringInfo.ParseCombiningCharacters(text);
        int count = Math.Min(maxGlyphs, indexes.Length);
        var result = new string[count];
        for (int i = 0; i < count; i++)
        {
            int start = indexes[i];
            int end = i + 1 < indexes.Length ? indexes[i + 1] : text.Length;
            result[i] = text[start..end];
        }
        if (indexes.Length > maxGlyphs) result[^1] = "…";
        return result;
    }
}
