using System;
using System.Drawing;

namespace Satou.Desktop;

// S11-D2B6: pure, bounded visual policy. No model text, tools, file reads
// or remote images enter this path. Usable by any visual character.
internal static class DockTransitPolicy
{
    internal static bool ValidStyle(string? v) =>
        v is "off" or "fade" or "electric" or "glitch" or
            "electric-glitch" or "capri-glitch" or
            "capri-ribbons";
    // An Appearance selector for other packs must NOT change Capri.
    // Keep the preference routing testable without a WinForms window.
    internal static BehaviorPreferences WithStyle(BehaviorPreferences current,
        string packId, string style)
    {
        if (!ValidStyle(style)) return current;
        return packId == "capri-desktop"
            ? current with { TransitCapriStyle = style }
            : current with { TransitOtherStyle = style };
    }

    internal static bool ValidScope(string? v) =>
        v is "all" or "summon-hide" or "recall";
    internal static bool ValidSpeed(string? v) =>
        v is "fast" or "normal" or "dramatic";
    internal static bool ValidIntensity(string? v) =>
        v is "low" or "medium" or "high";

    internal static bool ValidLinePattern(string? v) =>
        v is "clean" or "jagged" or "fractured" or "chaotic";

    internal static bool ValidColor(string? v)
    {
        if (v == "auto") return true;
        if (v is null || v.Length != 7 || v[0] != '#') return false;
        for (int i = 1; i < 7; i++)
            if (!Uri.IsHexDigit(v[i])) return false;
        return true;
    }

    internal static Color ResolveColor(string? hex, Color fallback)
    {
        if (!ValidColor(hex) || hex == "auto") return fallback;
        return Color.FromArgb(Convert.ToInt32(hex!.Substring(1, 2), 16),
            Convert.ToInt32(hex.Substring(3, 2), 16),
            Convert.ToInt32(hex.Substring(5, 2), 16));
    }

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

    // Random surface travel is distinct from summon/hide/recall scope.
    // Apply the selected Capri FX even when dock scope excludes recall.
    internal static string RandomTeleportStyle(BehaviorPreferences p,
        string packId)
    {
        string style = packId == "capri-desktop"
            ? p.TransitCapriStyle : p.TransitOtherStyle;
        return ValidStyle(style) ? style : "off";
    }

    // Fast must be genuinely fast even for Eco. Custom duration overrides
    // the preset, but cannot create a zero-duration or unbounded animation.
    internal static int DurationMs(string speed, string motion,
        int customDurationMs = 0)
    {
        int duration = customDurationMs is >= 100 and <= 1800
            ? customDurationMs
            : speed switch {
                "fast" => 140, "normal" => 360, "dramatic" => 800, _ => 360
            };
        // Eco has a 6 FPS cap during transitions; use a small allowance,
        // not the previous 650 ms minimum which made Fast feel very slow.
        return motion == "eco" ? Math.Max(220, duration * 5 / 4) : duration;
    }

    // Ribbons need enough visible time for gather, travel and reform.
    // Explicit custom durations retain user control, as does Fast mode.
    internal static int DurationForStyle(string style, string speed,
        string motion, int customDurationMs = 0)
    {
        int duration = DurationMs(speed, motion, customDurationMs);
        if (style != "capri-ribbons" || customDurationMs != 0)
            return duration;
        return speed == "fast" ? Math.Max(280, duration) :
            Math.Max(720, duration);
    }

    // Classic leave.png needs 12 frames (~800 ms). Fast and explicitly short
    // custom times should use the normal-body fade, not silently stretch
    // the requested teleport to a full leave animation.
    internal static bool UseClassicLeave(string speed, string motion,
        int customDurationMs) =>
        customDurationMs == 0 ? speed != "fast" :
            DurationMs(speed, motion, customDurationMs) >=
                (motion == "eco" ? CapriDockTransition.ClassicEcoMs :
                    CapriDockTransition.ClassicMs);

    // Procedural ribbons need space for their curved flight path.
    internal static int OverlayPadding(string style) => style switch {
        "capri-ribbons" => CapriRibbonsFx.Padding,
        "capri-glitch" => 118,
        _ => 70
    };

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

    internal static (Color Primary, Color Secondary) Palette(string packId,
        BehaviorPreferences? preferences = null, string? style = null)
    {
        var defaults = style is "capri-glitch" or "capri-ribbons"
            ? (Color.FromArgb(255, 35, 106), Color.FromArgb(48, 250, 153))
            : packId switch {
            "capri-desktop" => (Color.FromArgb(255, 44, 120),
                Color.FromArgb(145, 94, 248)),
            "capri-core" => (Color.FromArgb(65, 245, 171),
                Color.FromArgb(42, 198, 240)),
            _ => (Color.FromArgb(88, 174, 255),
                Color.FromArgb(172, 121, 244))
        };
        return (ResolveColor(preferences?.TransitPrimaryColor, defaults.Item1),
            ResolveColor(preferences?.TransitSecondaryColor, defaults.Item2));
    }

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
