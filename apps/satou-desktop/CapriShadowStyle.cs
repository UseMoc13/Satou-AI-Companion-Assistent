using System;
using System.Drawing;
using System.Globalization;

namespace Satou.Desktop;

// Data-only shadow style: bounded values, no files or network access.
internal static class CapriShadowStyle
{
    internal const string DefaultColor = "#30283F";
    internal const int DefaultOpacity = 8;
    internal const int DefaultLayers = 2;
    internal const int MaximumOpacity = 35;
    internal const int MaximumLayers = 4;

    internal static bool ValidColor(string? hex)
    {
        if (hex is not { Length: 7 } || hex[0] != '#') return false;
        for (int i = 1; i < 7; i++)
        {
            char value = hex[i];
            if (!(value is >= '0' and <= '9' or
                >= 'a' and <= 'f' or >= 'A' and <= 'F')) return false;
        }
        return true;
    }

    internal static bool Valid(string? color, int opacity, int layers) =>
        ValidColor(color) && opacity is >= 0 and <= MaximumOpacity &&
        layers is >= 1 and <= MaximumLayers;

    internal static Color ParseColor(string color)
    {
        string hex = ValidColor(color) ? color : DefaultColor;
        return Color.FromArgb(
            byte.Parse(hex.Substring(1, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture),
            byte.Parse(hex.Substring(3, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture),
            byte.Parse(hex.Substring(5, 2), NumberStyles.HexNumber, CultureInfo.InvariantCulture));
    }

    internal static string ToHex(Color color) =>
        $"#{color.R:X2}{color.G:X2}{color.B:X2}";

    // Total darkness is intentionally lower than V2: each following
    // silhouette fades rather than stacking full opacity.
    internal static float LayerOpacity(int percent, int index) =>
        Math.Clamp(percent / 100f, 0f, MaximumOpacity / 100f) /
        (1f + Math.Max(0, index) * 0.65f);
}
