using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

// An original procedural implementation of the gather -> flowing ribbons ->
// reform sequence used by Capri Desktop. No borrowed sprites or form.png.
// All coordinates belong to the existing transparent transit overlay.
internal static class CapriRibbonsFx
{
    internal const int Padding = 142;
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
             (3f + 2f * strand));
        // Gradual acceleration out of the source, then settle at destination.
        float eased = Smooth(u);
        return new PointF(from.X + dx * eased + nx * sway,
            from.Y + dy * eased + ny * sway);
    }

    private static void Ball(Graphics g, PointF center, float size,
        float strength, Color pink, Color green, bool reform)
    {
        if (strength <= .002f) return;
        for (int i = 0; i < StrandCount; i++)
        {
            float tilt = i * .71f;
            float radius = size * (.46f + .10f * (i % 3));
            var points = new PointF[25];
            for (int j = 0; j < points.Length; j++)
            {
                float a = j / 24f * MathF.PI * 2f + tilt;
                float phase = reform ? -a : a;
                float ripple = 1f + .15f * MathF.Sin(phase * 3f + i);
                points[j] = new PointF(center.X +
                    MathF.Cos(a) * radius * ripple,
                    center.Y + MathF.Sin(a) * radius * ripple * .70f);
            }
            using var pen = new Pen(Color.FromArgb(
                Math.Clamp((int)(180 * strength), 0, 220),
                i % 3 == 1 ? green : pink),
                i % 3 == 1 ? 1.4f : 2.2f);
            g.DrawLines(pen, points);
        }
        using var core = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(120 * strength), 0, 180), pink));
        g.FillEllipse(core, center.X - 2.5f, center.Y - 2.5f, 5f, 5f);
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
        float ballSize = (13f + thickness * 1.4f) * intensity;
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
                float lift = MathF.Min(35f, 7f + distance * .065f);
                for (int n = 0; n < StrandCount; n++)
                {
                    float delay = .045f * n;
                    float head = Math.Clamp((moving - delay) / (1f - delay), 0f, 1f);
                    float tail = Math.Clamp(head - (.28f + n * .025f), 0f, 1f);
                    if (head <= tail + .003f) continue;
                    const int samples = 18;
                    var upper = new PointF[samples + 1];
                    var lower = new PointF[samples + 1];
                    float half = MathF.Max(.7f, thickness * (n % 2 == 0 ? .65f : .24f));
                    for (int j = 0; j <= samples; j++)
                    {
                        float u = tail + (head - tail) * j / samples;
                        PointF point = Curve(from, to, u, lift * (n % 2 == 0 ? 1f : -1f), n);
                        float wave = MathF.Sin(j / (float)samples * MathF.PI);
                        float width = half * (.2f + wave * 1.2f);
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
                        n % 2 == 0 ? 205 : 175, n % 3 == 1 ? green : pink));
                    g.FillPolygon(ink, ribbon);
                    // A few glints drift with the ribbon, like hair flecks.
                    if (n % 2 == 0)
                    {
                        using var fleck = new SolidBrush(Color.FromArgb(190, Color.White));
                        for (int k = 3; k < samples; k += 6)
                        {
                            var p = upper[k];
                            float sparkle = 1f + MathF.Abs(Hash(n, k));
                            g.FillEllipse(fleck, p.X, p.Y, sparkle * 1.4f,
                                sparkle * 1.4f);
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
