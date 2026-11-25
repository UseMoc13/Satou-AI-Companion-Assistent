using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

// An adapted, procedural interpretation of Capri Desktop's six-strand
// gather -> travel -> reform sequence. Source: lachydotmcg/capri-desktop
// (PolyForm Noncommercial 1.0.0, required attribution in project docs).
// No copied image assets or form.png.
// All coordinates belong to the existing transparent transit overlay.
internal static class CapriRibbonsFx
{
    internal const int Padding = 210;
    internal const int StrandCount = 6;
    internal const float Gather = .27f;
    internal const float Arrival = .78f;

    internal static float Smooth(float x)
    {
        x = Math.Clamp(x, 0f, 1f);
        return x * x * (3f - 2f * x);
    }

    internal static float TravelProgress(float t) =>
        Smooth((t - Gather) / (Arrival - Gather));

    private static float Hash(int index, int seed) =>
        MathF.Sin(index * 13.31f + seed * 37.71f) * .5f +
        MathF.Sin(index * 4.17f - seed * 17.47f) * .5f;

    private static PointF Curve(Point from, Point to, float u, float lift, int strand)
    {
        float dx = to.X - from.X, dy = to.Y - from.Y;
        float length = MathF.Max(1f, MathF.Sqrt(dx * dx + dy * dy));
        float nx = -dy / length, ny = dx / length;
        float sway = MathF.Sin(u * MathF.PI) *
            (lift * (.52f + .18f * strand) +
             MathF.Sin((u * 2.4f + strand * .21f) * MathF.PI * 2f) *
             (7f + 3f * strand));
        // Gradual acceleration out of the source, then settle at destination.
        float eased = Smooth(u);
        return new PointF(from.X + dx * eased + nx * sway,
            from.Y + dy * eased + ny * sway);
    }

    // Wide, overlapping coiled strips make the energy read as a condensed
    // body instead of a few thin circular lines. No third-party images.
    private static void Ball(Graphics g, PointF center, float size,
        float strength, Color pink, Color green, bool reform)
    {
        if (strength <= .002f) return;
        float phase = reform ? -1f : 1f;
        for (int i = 0; i < StrandCount; i++)
        {
            float angleOffset = i * 1.13f;
            var outer = new PointF[33];
            var inner = new PointF[33];
            for (int j = 0; j < 33; j++)
            {
                float u = j / 32f;
                float a = angleOffset + phase * u * MathF.PI *
                    (2.6f + .31f * i);
                float r = size * (.20f + .65f * (1f - u)) *
                    (1f + .12f * MathF.Sin(u * 13f + i));
                float width = size * (i % 3 == 1 ? .047f : .12f) *
                    (.28f + MathF.Sin(u * MathF.PI));
                float x = MathF.Cos(a), y = MathF.Sin(a) * .77f;
                outer[j] = new PointF(center.X + x * (r + width),
                    center.Y + y * (r + width));
                inner[j] = new PointF(center.X + x * (r - width),
                    center.Y + y * (r - width));
            }
            var polygon = new PointF[66];
            for (int j = 0; j < 33; j++)
            {
                polygon[j] = outer[j];
                polygon[65 - j] = inner[j];
            }
            using var ink = new SolidBrush(Color.FromArgb(
                Math.Clamp((int)((i % 3 == 1 ? 175 : 220) * strength),
                    0, 245), i % 3 == 1 ? green : pink));
            g.FillPolygon(ink, polygon);
        }
        using var core = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(170 * strength), 0, 210), pink));
        float coreSize = size * .18f;
        g.FillEllipse(core, center.X - coreSize, center.Y - coreSize,
            coreSize * 2f, coreSize * 2f);
    }

    // Useful for tests and deterministic frame sampling, including identical
    // endpoints (summon/hide and interrupted scene moves).
    internal static void Draw(Graphics g, Point from, Point to, float progress,
        BehaviorPreferences prefs, Color pink, Color green)
    {
        float t = Math.Clamp(progress, 0f, 1f);
        float distance = MathF.Sqrt((to.X - from.X) * (float)(to.X - from.X) +
            (to.Y - from.Y) * (float)(to.Y - from.Y));
        float intensity = prefs.TransitIntensity switch {
            "high" => 1.23f, "low" => .72f, _ => 1f
        };
        float thickness = Math.Clamp(prefs.TransitLineWidth, 1, 10);
        // Larger source/reform coil and thicker hair-colored strips. The
        // intensity selector controls density and scale; cap the width
        // so the transparent overlay stays bounded on smaller monitors.
        float ballSize = MathF.Min(70f, (26f + thickness * 2.8f) * intensity);
        var saved = g.Save();
        try
        {
            g.SmoothingMode = SmoothingMode.AntiAlias;
            g.CompositingMode = CompositingMode.SourceOver;

            // Gather at the source without leaking any pixels afterward.
            if (t < Gather)
            {
                float grow = Smooth(t / Gather);
                Ball(g, from, ballSize * (.36f + .64f * grow),
                    MathF.Min(1f, grow * 2f), pink, green, false);
            }

            // Each strand is a short, individually delayed segment, never a
            // permanently filled line between source and destination.
            if (t >= Gather && t <= Arrival)
            {
                float moving = (t - Gather) / (Arrival - Gather);
                float lift = MathF.Min(76f, 16f + distance * .095f);
                for (int n = 0; n < StrandCount; n++)
                {
                    float delay = .028f * n;
                    float head = Math.Clamp((moving - delay) / (1f - delay), 0f, 1f);
                    float tail = Math.Clamp(head - (.38f + n * .026f), 0f, 1f);
                    if (head <= tail + .003f) continue;
                    const int samples = 32;
                    var upper = new PointF[samples + 1];
                    var lower = new PointF[samples + 1];
                    float widthFactor = n % 3 == 1 ? .55f :
                        n % 3 == 2 ? 1.45f : 1.95f;
                    float half = MathF.Max(1.8f,
                        (3.4f + thickness * 1.15f) * widthFactor * intensity);
                    for (int j = 0; j <= samples; j++)
                    {
                        float u = tail + (head - tail) * j / samples;
                        PointF point = Curve(from, to, u, lift * (n % 2 == 0 ? 1f : -1f), n);
                        float wave = MathF.Sin(j / (float)samples * MathF.PI);
                        float twist = .50f + .50f * MathF.Cos(
                            u * MathF.PI * (3.5f + .4f * n) + n * .73f);
                        float width = half * (.08f + wave * (.60f + twist * .75f));
                        float angle = (u + n * .17f) * MathF.PI * 3f;
                        upper[j] = new PointF(point.X + MathF.Cos(angle) * width,
                            point.Y + MathF.Sin(angle) * width);
                        lower[j] = new PointF(point.X - MathF.Cos(angle) * width,
                            point.Y - MathF.Sin(angle) * width);
                    }
                    var ribbon = new PointF[(samples + 1) * 2];
                    for (int j = 0; j <= samples; j++)
                    {
                        ribbon[j] = upper[j];
                        ribbon[ribbon.Length - j - 1] = lower[j];
                    }
                    using var ink = new SolidBrush(Color.FromArgb(
                        n % 2 == 0 ? 235 : 200, n % 3 == 1 ? green : pink));
                    g.FillPolygon(ink, ribbon);
                    // A few glints drift with the ribbon, like hair flecks.
                    if (n % 2 == 0)
                    {
                        using var fleck = new SolidBrush(Color.FromArgb(190, Color.White));
                        for (int k = 3; k < samples; k += 4)
                        {
                            var p = upper[k];
                            float sparkle = 1.4f + 1.7f * MathF.Abs(Hash(n, k));
                            g.FillEllipse(fleck, p.X, p.Y, sparkle * 1.6f,
                                sparkle * 1.6f);
                        }
                    }
                }
            }

            // Reform at destination and fade the ball away to transparent.
            if (t >= Arrival)
            {
                float fade = 1f - Smooth((t - Arrival) / (1f - Arrival));
                Ball(g, to, ballSize * (.65f + .35f * fade),
                    fade, pink, green, true);
            }
        }
        finally { g.Restore(saved); }
    }
}
