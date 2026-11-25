using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

// A purely procedural interpretation of the owner's neon slash preview.
// No PNG sheets, image generation, file access, shaders or extra windows.
// The regular DockTransitOverlay owns composition and the transit timer.
internal static class CapriRiftFx
{
    internal const int Frames = 14;
    internal const int Padding = 170;

    internal static int FrameAt(float progress) =>
        Math.Clamp((int)(Math.Clamp(progress, 0f, 1f) * Frames),
            0, Frames - 1);

    internal static float LocalProgress(float progress, float start, float end) =>
        Math.Clamp((progress - start) / (end - start), 0f, 1f);

    internal static float Radius(float progress, string intensity)
    {
        float u = (FrameAt(progress) + 1f) / Frames;
        float strength = intensity == "high" ? 1.10f :
            intensity == "low" ? .70f : .90f;
        return (10f + 115f * MathF.Pow(u, .85f)) * strength;
    }

    internal static float Alpha(float progress)
    {
        float u = (FrameAt(progress) + 1f) / Frames;
        float fadeIn = Math.Clamp(u / .16f, 0f, 1f);
        float fadeOut = Math.Clamp((1f - u) / .25f, 0f, 1f);
        return fadeIn * fadeOut;
    }

    internal static void Draw(Graphics g, Point from, Point to, float progress,
        BehaviorPreferences preferences, Color primary, Color secondary)
    {
        float t = Math.Clamp(progress, 0f, 1f);
        // Both phases burst *from a center*, rather than using the
        // sprawling ribbons drawn across the avatar-to-dock path.
        // The departing center fades before the arriving center peaks.
        if (t < .64f)
            DrawCenter(g, new PointF(from.X, from.Y),
                LocalProgress(t, 0f, .64f), preferences, primary, secondary,
                departing: true);
        if (t > .36f)
            DrawCenter(g, new PointF(to.X, to.Y),
                LocalProgress(t, .36f, 1f), preferences, primary, secondary,
                departing: false);
    }

    private static void DrawCenter(Graphics g, PointF center, float progress,
        BehaviorPreferences preferences, Color pink, Color lime,
        bool departing)
    {
        float u = (FrameAt(progress) + 1f) / Frames;
        float opacity = Alpha(progress);
        if (opacity <= .002f) return;
        float radius = Radius(progress, preferences.TransitIntensity);
        int slashCount = preferences.TransitIntensity == "high" ? 5 : 4;
        float lineWidth = Math.Clamp(preferences.TransitLineWidth, 1, 10);
        int mainAlpha = Math.Clamp((int)(210f * opacity), 0, 215);
        int accentAlpha = Math.Clamp((int)(192f * opacity), 0, 200);

        var saved = g.Save();
        try
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.CompositingMode = CompositingMode.SourceOver;

            // Four or five controlled tapered slashes: the width is
            // concentrated mid-blade and each starts at the SAME core.
            // Shapes grow in short, deterministic 14-frame intervals.
            for (int n = 0; n < slashCount; n++)
            {
                float angle = -1.35f + n * (2f * MathF.PI / slashCount) +
                    (departing ? u * .13f : -u * .11f);
                float dx = MathF.Cos(angle), dy = MathF.Sin(angle);
                float nx = -dy, ny = dx;
                float span = radius * (.81f + .15f *
                    MathF.Sin(n * 2.45f));
                float width = (2.1f + lineWidth * .60f) *
                    (.58f + u * 1.3f);

                PointF At(float radial, float sideways) =>
                    new(center.X + dx * radial + nx * sideways,
                        center.Y + dy * radial + ny * sideways);

                PointF[] blade = {
                    At(0f, -width * .18f),
                    At(span * .26f, width * .75f),
                    At(span * .60f, width * 1.08f),
                    At(span, 0f),
                    At(span * .72f, -width * .22f),
                    At(span * .36f, -width * .48f)
                };
                using var magenta = new SolidBrush(Color.FromArgb(
                    Math.Clamp(mainAlpha - (n % 2) * 27, 0, 215), pink));
                g.FillPolygon(magenta, blade);

                // Sparse fine cuts reach slightly past the main blades,
                // echoing the thin 006–010 streaks in the preview.
                if (n % 2 == 0)
                {
                    using var fine = new Pen(Color.FromArgb(
                        Math.Clamp((int)(132f * opacity), 0, 160), pink),
                        Math.Max(1f, lineWidth * .28f));
                    g.DrawLine(fine, At(span * .47f, -width * 1.2f),
                        At(span * 1.12f, -width * .55f));
                }

                // Rare lime accent, only during the energetic middle.
                if (n == 1 && u is >= .34f and <= .89f)
                {
                    using var flash = new Pen(
                        Color.FromArgb(accentAlpha, lime),
                        Math.Max(1.1f, lineWidth * .42f));
                    g.DrawLine(flash, At(span * .12f, -width * .55f),
                        At(span * .87f, width * .12f));
                }
            }

            // Small, centralized fracture pulse near the climax.
            // Never fill the screen or draw an opaque background.
            if (u is >= .48f and <= .96f)
            {
                float sparkRadius = (8f + 11f * opacity) *
                    (preferences.TransitIntensity == "high" ? 1.10f : 1f);
                var star = new PointF[10];
                for (int i = 0; i < star.Length; i++)
                {
                    float a = i * MathF.PI / 5f - .28f;
                    float r = i % 2 == 0 ? sparkRadius : sparkRadius * .22f;
                    star[i] = new PointF(center.X + MathF.Cos(a) * r,
                        center.Y + MathF.Sin(a) * r);
                }
                using var starInk = new SolidBrush(Color.FromArgb(
                    Math.Clamp((int)(190f * opacity), 0, 200), pink));
                g.FillPolygon(starInk, star);
            }
        }
        finally { g.Restore(saved); }
    }
}
