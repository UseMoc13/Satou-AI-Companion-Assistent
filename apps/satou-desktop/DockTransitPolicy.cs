using System;
using System.Drawing;

namespace Satou.Desktop;

// S11-D2B6: pure, bounded visual policy. No model text, tools, file reads
// or remote images enter this path. Usable by any visual character.
internal static class DockTransitPolicy
{
    internal static bool ValidStyle(string? v) =>
        v is "off" or "fade" or "electric" or "glitch";
    internal static bool ValidScope(string? v) =>
        v is "all" or "summon-hide" or "recall";
    internal static bool ValidSpeed(string? v) =>
        v is "fast" or "normal" or "dramatic";
    internal static bool ValidIntensity(string? v) =>
        v is "low" or "medium" or "high";

    internal static string Style(BehaviorPreferences p, string packId, string action)
    {
        if (action is not ("summon" or "hide" or "recall"))
            return "off";
        if (p.TransitScope == "recall" && action != "recall" ||
            p.TransitScope == "summon-hide" && action == "recall")
            return "off";
        string style = packId == "capri-desktop"
            ? p.TransitCapriStyle : p.TransitOtherStyle;
        return ValidStyle(style) ? style : "off";
    }

    internal static int DurationMs(string speed, string motion)
    {
        int duration = speed switch {
            "fast" => 280, "normal" => 460, "dramatic" => 740, _ => 460
        };
        // AnimationPolicy caps Eco at 6 fps. Give it extra frames.
        return motion == "eco" ? Math.Max(650, duration * 3 / 2) : duration;
    }

    internal static Rectangle BoundsFor(Point from, Point to,
        Rectangle virtualScreen, int padding = 70)
    {
        if (virtualScreen.Width <= 0 || virtualScreen.Height <= 0)
            return Rectangle.Empty;
        int minX = Math.Max(virtualScreen.Left,
            Math.Min(from.X, to.X) - padding);
        int minY = Math.Max(virtualScreen.Top,
            Math.Min(from.Y, to.Y) - padding);
        int maxX = Math.Min(virtualScreen.Right,
            Math.Max(from.X, to.X) + padding);
        int maxY = Math.Min(virtualScreen.Bottom,
            Math.Max(from.Y, to.Y) + padding);
        if (maxX <= minX || maxY <= minY ||
            (long)(maxX - minX) * (maxY - minY) > 6_000_000)
            return Rectangle.Empty; // Avoid multi-monitor giant layered surfaces.
        return Rectangle.FromLTRB(minX, minY, maxX, maxY);
    }

    internal static (Color Primary, Color Secondary) Palette(string packId) =>
        packId switch {
            "capri-desktop" => (Color.FromArgb(255, 44, 120),
                Color.FromArgb(145, 94, 248)),
            "capri-core" => (Color.FromArgb(65, 245, 171),
                Color.FromArgb(42, 198, 240)),
            _ => (Color.FromArgb(88, 174, 255),
                Color.FromArgb(172, 121, 244))
        };

    internal static PointF Position(Point from, Point to, float progress)
    {
        float t = Math.Clamp(progress, 0f, 1f);
        t = t * t * (3f - 2f * t);
        return new PointF(from.X + (to.X - from.X) * t,
            from.Y + (to.Y - from.Y) * t);
    }

}


// A state policy used by AvatarForm. Only the GUI timer advances this state.
internal sealed class DockTransitSequence
{
    internal enum Stage { None, DismissOut, RecallOut, SummonIn, RecallIn }
    internal Stage Current { get; private set; }
    private long start;
    private int duration;
    internal bool Active => Current != Stage.None;
    internal int Duration => duration;

    internal void Start(Stage stage, long now, int milliseconds)
    {
        if (stage == Stage.None || now < 0 || milliseconds < 100 ||
            milliseconds > 3000)
            throw new ArgumentOutOfRangeException(nameof(milliseconds));
        Current = stage;
        start = now;
        duration = milliseconds;
    }

    internal float Progress(long now)
    {
        if (!Active) return 1f;
        return Math.Clamp((now - start) / (float)duration, 0f, 1f);
    }

    internal bool Finished(long now) => Active && now >= start + duration;
    internal void Cancel()
    {
        Current = Stage.None;
        start = 0;
        duration = 0;
    }
}
