using System;
using System.Drawing;
using System.Globalization;

namespace Satou.Desktop;

// Individual shadow settings. X/Y stay in screen-space (not mirrored
// when the body flips), so each layer keeps the artist-chosen direction.
internal sealed record CapriShadowLayerSettings(
    string Color, int Opacity, int X, int Y)
{
    internal bool Valid => CapriShadowStyle.ValidColor(Color) &&
        Opacity is >= 0 and <= CapriShadowStyle.MaximumOpacity &&
        X is >= -CapriShadowStyle.MaximumOffset and <= CapriShadowStyle.MaximumOffset &&
        Y is >= -CapriShadowStyle.MaximumOffset and <= CapriShadowStyle.MaximumOffset;
}

// Data-only shadow style: bounded values, no files or network access.
internal static class CapriShadowStyle
{
    internal const string DefaultColor = "#30283F";
    internal const int DefaultOpacity = 8;
    internal const int DefaultLayers = 2;
    internal const int MaximumOpacity = 100;
    internal const int DefaultOffsetX = 22;
    internal const int DefaultOffsetY = 4;
    internal const int MaximumOffset = 100;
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

    internal static bool Valid(string? color, int opacity, int layers,
        int offsetX = DefaultOffsetX, int offsetY = DefaultOffsetY) =>
        ValidColor(color) && opacity is >= 0 and <= MaximumOpacity &&
        layers is >= 1 and <= MaximumLayers &&
        offsetX is >= -MaximumOffset and <= MaximumOffset &&
        offsetY is >= -MaximumOffset and <= MaximumOffset;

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

    // Null profiles mean a V5/older file. Preserve its saved tint/opacity
    // while constructing two independently directed layers. Persist only
    // after the user edits a layer.
    // A cosmetic micro-glitch changes only the sprite artwork, not the
    // floating-idle state or its already configured permanent shadows.
    // Keep the same eligibility for idle and idle_blink_glitch. Drawing
    // order (shadow first, sprite second) is handled by AvatarForm.
    // Sixth argument is falling, NOT voiceIdle. Voice is orthogonal to
    // physics: lip sync can change frames while the floating silhouette
    // and its shadow remain active throughout processing/speaking.
    internal static bool ShowModernIdle(bool physicsActive, bool floating,
        bool dragging, bool walking, bool idlePose, bool falling,
        bool teleporting) => physicsActive && floating && !dragging &&
            !walking && idlePose && !falling && !teleporting;

    internal static CapriShadowLayerSettings[] EffectiveLayers(BehaviorPreferences p)
    {
        if (p.CapriShadowProfiles is { Length: MaximumLayers } saved &&
            Array.TrueForAll(saved, layer => layer is { Valid: true }))
            return (CapriShadowLayerSettings[])saved.Clone();
        int x = p.CapriShadowOffsetX;
        int y = p.CapriShadowOffsetY;
        return new[] {
            new CapriShadowLayerSettings(p.CapriShadowColor,
                p.CapriShadowOpacity, x, y),
            new CapriShadowLayerSettings(p.CapriShadowColor,
                p.CapriShadowOpacity, -x, -y),
            new CapriShadowLayerSettings(p.CapriShadowColor,
                p.CapriShadowOpacity, x, -y),
            new CapriShadowLayerSettings(p.CapriShadowColor,
                p.CapriShadowOpacity, -x, y)
        };
    }

    internal static bool ValidProfiles(CapriShadowLayerSettings[]? profiles) =>
        profiles == null ||
        (profiles.Length == MaximumLayers &&
         Array.TrueForAll(profiles, layer => layer is { Valid: true }));

    internal static BehaviorPreferences UpdateLayer(BehaviorPreferences p,
        int index, CapriShadowLayerSettings layer)
    {
        if (index < 0 || index >= MaximumLayers || !layer.Valid)
            return p;
        var layers = EffectiveLayers(p);
        layers[index] = layer;
        return p with { CapriShadowProfiles = layers };
    }

    internal static Point ExactLayerOffset(CapriShadowLayerSettings layer,
        long now, bool floating, int index)
    {
        if (!floating) return new Point(layer.X, layer.Y);
        float delayed = CapriGravityMotion.BobY(
            now - 140L * (index + 1), true);
        float current = CapriGravityMotion.BobY(now, true);
        return new Point(layer.X, layer.Y +
            (int)Math.Round(delayed - current));
    }

    // Total darkness is intentionally lower than V2: each following
    // silhouette fades rather than stacking full opacity.
    // One source of truth shared by rendering and pixel smoke tests.
    // Alpha is multiplied by source PNG alpha, RGB is replaced by tint.
    internal static System.Drawing.Imaging.ColorMatrix TintMatrix(
        string color, int percent, int layer)
    {
        Color tint = ParseColor(color);
        return new System.Drawing.Imaging.ColorMatrix
        {
            Matrix00 = 0f, Matrix11 = 0f, Matrix22 = 0f,
            Matrix33 = LayerOpacity(percent, layer),
            Matrix40 = tint.R / 255f,
            Matrix41 = tint.G / 255f,
            Matrix42 = tint.B / 255f,
            Matrix44 = 1f
        };
    }

    internal static Point TrailOffset(long now, int layer,
        int offsetX, int offsetY, bool floating = true) {
        Point trailing = CapriGravityMotion.ShadowTrail(now, floating, layer);
        return new Point(offsetX + trailing.X, offsetY + trailing.Y);
    }

    internal static float LayerOpacity(int percent, int index) =>
        Math.Clamp(percent / 100f, 0f, MaximumOpacity / 100f) /
        (1f + Math.Max(0, index) * 0.65f);
}
