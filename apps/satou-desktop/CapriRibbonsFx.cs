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
    internal const int Padding = 280;
    internal const int StrandCount = 6;
    internal const float Gather = .27f;
    internal const float Arrival = .78f;

    internal static bool ValidPreset(string? preset) =>
        preset is "soft" or "balanced" or "wild" or "capri-like" or "custom";

    internal static BehaviorPreferences ApplyPreset(BehaviorPreferences p, string preset) =>
        preset switch
        {
            "soft" => p with {
                TransitRibbonPreset = "soft", TransitRibbonThickness = 5,
                TransitRibbonVariance = 20, TransitRibbonCurve = 45,
                TransitRibbonJump = 10, TransitRibbonJitter = 15,
                TransitRibbonTwist = 35, TransitRibbonCount = 5,
                TransitRibbonFlecks = 35 },
            "balanced" => p with {
                TransitRibbonPreset = "balanced", TransitRibbonThickness = 7,
                TransitRibbonVariance = 45, TransitRibbonCurve = 65,
                TransitRibbonJump = 35, TransitRibbonJitter = 28,
                TransitRibbonTwist = 55, TransitRibbonCount = 6,
                TransitRibbonFlecks = 60 },
            "wild" => p with {
                TransitRibbonPreset = "wild", TransitRibbonThickness = 9,
                TransitRibbonVariance = 70, TransitRibbonCurve = 82,
                TransitRibbonJump = 60, TransitRibbonJitter = 48,
                TransitRibbonTwist = 72, TransitRibbonCount = 8,
                TransitRibbonFlecks = 80 },
            "capri-like" => p with {
                TransitRibbonPreset = "capri-like", TransitRibbonThickness = 9,
                TransitRibbonVariance = 65, TransitRibbonCurve = 72,
                TransitRibbonJump = 42, TransitRibbonJitter = 25,
                TransitRibbonTwist = 78, TransitRibbonCount = 6,
                TransitRibbonFlecks = 90 },
            _ => p
        };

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

    // The trajectory has a stable overall arc, traveling soft noise,
    // and a smooth localized hop. No per-frame random numbers: adjacent
    // frames remain continuous and no strand jumps discontinuously.
    private static PointF Curve(Point from, Point to, float u, float moving,
        float distance, int strand, BehaviorPreferences prefs, int seed)
    {
        float dx = to.X - from.X, dy = to.Y - from.Y;
        float length = MathF.Max(1f, distance);
        float nx = -dy / length, ny = dx / length;
        float envelope = MathF.Sin(MathF.PI * u);
        float direction = (strand + (seed & 1)) % 2 == 0 ? 1f : -1f;
        float phase = strand * 1.39f + (seed % 97) * .041f;
        float arc = envelope * (7f + MathF.Min(75f, distance * .065f)) *
            prefs.TransitRibbonCurve / 65f * direction;
        float fine = envelope * prefs.TransitRibbonJitter * .28f *
            (MathF.Sin(u * (15f + strand * .7f) + phase + moving * 3.2f)
            + .45f * MathF.Sin(u * 29f - phase * .6f - moving * 2.0f));
        float hopAt = .20f + .12f * (strand % 4) +
            .045f * MathF.Sin(moving * MathF.PI * 2f + phase);
        float hopDistance = (u - hopAt) / .115f;
        float hop = envelope * prefs.TransitRibbonJump * .70f *
            MathF.Exp(-hopDistance * hopDistance) * direction;
        float sway = Math.Clamp(arc + fine + hop, -155f, 155f);
        float eased = Smooth(u);
        return new PointF(from.X + dx * eased + nx * sway,
            from.Y + dy * eased + ny * sway);
    }

    // Wide, overlapping coiled strips make the energy read as a condensed
    // body instead of a few thin circular lines. No third-party images.
    private static void Ball(Graphics g, PointF center, float size,
        float strength, Color pink, Color green, bool reform, int count)
    {
        if (strength <= .002f) return;
        float phase = reform ? -1f : 1f;
        for (int i = 0; i < count; i++)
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
        BehaviorPreferences prefs, Color pink, Color green, int seed = 0)
    {
        float t = Math.Clamp(progress, 0f, 1f);
        float distance = MathF.Sqrt((to.X - from.X) * (float)(to.X - from.X) +
            (to.Y - from.Y) * (float)(to.Y - from.Y));
        float intensity = prefs.TransitIntensity switch {
            "high" => 1.23f, "low" => .72f, _ => 1f
        };
        float thickness = prefs.TransitRibbonThickness;
        // Larger source/reform coil and thicker hair-colored strips. The
        // intensity selector controls density and scale; cap the width
        // so the transparent overlay stays bounded on smaller monitors.
        float ballSize = MathF.Min(90f, (28f + thickness * 3.2f) * intensity);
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
                    MathF.Min(1f, grow * 2f), pink, green, false,
                    prefs.TransitRibbonCount);
            }

            // Each strand is a short, individually delayed segment, never a
            // permanently filled line between source and destination.
            if (t >= Gather && t <= Arrival)
            {
                float moving = (t - Gather) / (Arrival - Gather);
                // Each strip takes a different route; width may bulge near the head.
                for (int n = 0; n < prefs.TransitRibbonCount; n++)
                {
                    float delay = .028f * n;
                    float head = Math.Clamp((moving - delay) / (1f - delay), 0f, 1f);
                    float tail = Math.Clamp(head - (.38f + n * .026f), 0f, 1f);
                    if (head <= tail + .003f) continue;
                    const int samples = 36;
                    var upper = new PointF[samples + 1];
                    var lower = new PointF[samples + 1];
                    float widthFactor = n % 3 == 1 ? .55f :
                        n % 3 == 2 ? 1.45f : 1.95f;
                    float half = MathF.Max(1.8f,
                        (3.6f + thickness * 1.45f) * widthFactor * intensity);
                    for (int j = 0; j <= samples; j++)
                    {
                        float u = tail + (head - tail) * j / samples;
                        PointF point = Curve(from, to, u, moving, distance, n, prefs, seed);
                        float wave = MathF.Sin(j / (float)samples * MathF.PI);
                        float twist = .50f + .50f * MathF.Cos(
                            u * MathF.PI * (1.2f + prefs.TransitRibbonTwist * .045f +
                            .35f * n) + n * .73f + moving * .8f);
                        float bulge = 1f +
                            (prefs.TransitRibbonVariance / 100f) *
                            (.38f * MathF.Sin(u * 18f + n * 2.2f + seed * .013f) +
                             .24f * MathF.Sin(u * 39f - n + seed * .017f));
                        float width = half * MathF.Max(.18f, bulge) *
                            (.08f + wave * (.65f + twist * .80f));
                        float angle = (u + n * .17f) * MathF.PI *
                            (1f + prefs.TransitRibbonTwist / 22f);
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
                        int spacing = Math.Clamp(12 - prefs.TransitRibbonFlecks / 10,
                            2, 12);
                        if (prefs.TransitRibbonFlecks > 0)
                            for (int k = 3; k < samples; k += spacing)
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
                    fade, pink, green, true, prefs.TransitRibbonCount);
            }
        }
        finally { g.Restore(saved); }
    }
}
