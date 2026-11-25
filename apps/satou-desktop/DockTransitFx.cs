using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

// Local, procedural, display-only transit FX. Never loads custom shaders,
// executes scripts, examines the screen or reads external avatar assets.
internal static class DockTransitFx
{
    internal static void Draw(Graphics g, Point from, Point to, float progress,
        string style, BehaviorPreferences preferences, Color primary, Color secondary)
    {
        if (style is not ("electric" or "glitch" or "electric-glitch" or
            "capri-glitch" or "capri-rift" or "capri-ribbons") ||
            !preferences.Valid) return;

        float t = Math.Clamp(progress, 0f, 1f);
        float pulse = MathF.Sin(t * MathF.PI);
        PointF current = DockTransitPolicy.Position(from, to, t);
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.CompositingMode = CompositingMode.SourceOver;

        if (style == "capri-ribbons")
        {
            CapriRibbonsFx.Draw(g, from, to, t, preferences, primary, secondary);
            return;
        }

        if (style == "capri-rift")
        {
            CapriRiftFx.Draw(g, from, to, t, preferences, primary, secondary);
            return; // no extra rings/route fragments: clean center-origin VFX
        }

        if (style == "capri-glitch")
        {
            DrawCapriGlitch(g, from, current, t, pulse, preferences,
                primary, secondary);
        }
        if (style is "electric" or "electric-glitch")
            DrawElectric(g, from, current, t, pulse, preferences,
                primary, secondary);
        if (style is "glitch" or "electric-glitch")
            DrawGlitch(g, from, current, t, pulse, preferences,
                style == "electric-glitch" ? 0.65f : 1f, primary, secondary);

        if (preferences.TransitShowBurst)
        {
            DrawBurst(g, from, primary, (1f - t) * 0.60f + pulse * 0.18f);
            DrawBurst(g, Point.Round(current), secondary,
                t * 0.65f + pulse * 0.20f);
        }
    }

    private static float Noise(float a, float b, float c) =>
        MathF.Sin(a * 8.31f + b * 11.47f + c * 39.73f) * 0.60f +
        MathF.Sin(a * 21.49f - b * 7.13f + c * 18.07f) * 0.40f;

    private static void DrawElectric(Graphics g, Point from, PointF current,
        float t, float pulse, BehaviorPreferences p,
        Color primary, Color secondary)
    {
        float dx = current.X - from.X, dy = current.Y - from.Y;
        float length = MathF.Max(1f, MathF.Sqrt(dx * dx + dy * dy));
        float normalX = -dy / length, normalY = dx / length;

        int count = Math.Clamp(p.TransitLineCount +
            (p.TransitIntensity == "high" ? 2 : p.TransitIntensity == "low" ? -1 : 0),
            1, 8);
        int segments = p.TransitLinePattern switch {
            "clean" => 4, "fractured" => 20, "chaotic" => 24, _ => 12
        };
        float patternScale = p.TransitLinePattern switch {
            "clean" => 0.15f, "fractured" => 1.1f, "chaotic" => 1.45f,
            _ => 0.80f
        };
        float jitter = MathF.Min(36f, p.TransitJitter * 0.32f) *
            (0.30f + 0.70f * pulse) * patternScale;
        float thickness = MathF.Max(1f, p.TransitLineWidth);
        int outerAlpha = Math.Clamp((int)(42 + 88 * pulse), 0, 170);
        int coreAlpha = Math.Clamp((int)(86 + 160 * pulse), 0, 245);

        for (int n = 0; n < count; n++)
        {
            var points = new PointF[segments + 1];
            for (int i = 0; i <= segments; i++)
            {
                float ratio = i / (float)segments;
                // Lock both endpoints: lines must actually meet the avatar/dock.
                float offset = i == 0 || i == segments ? 0f :
                    Noise(i + n * 0.3f, n + 1f, t) * jitter +
                    (n - (count - 1) * 0.5f) * 1.6f;
                points[i] = new PointF(
                    from.X + dx * ratio + normalX * offset,
                    from.Y + dy * ratio + normalY * offset);
            }

            using var glow = new Pen(Color.FromArgb(outerAlpha, primary),
                thickness * 2.5f) { LineJoin = LineJoin.Round };
            using var core = new Pen(Color.FromArgb(coreAlpha,
                n % 2 == 0 ? secondary : primary),
                thickness * 0.75f) { LineJoin = LineJoin.Round };

            // Broken lightning creates distinctive fragmented arcs; no
            // giant screen-sized polygons or bright white filled flashes.
            if (p.TransitLinePattern == "fractured")
            {
                for (int i = 1; i < points.Length; i++)
                {
                    if ((i + n) % 6 == 0) continue;
                    g.DrawLine(glow, points[i - 1], points[i]);
                    g.DrawLine(core, points[i - 1], points[i]);
                }
            }
            else
            {
                g.DrawLines(glow, points);
                g.DrawLines(core, points);
            }

            if (p.TransitLinePattern is "fractured" or "chaotic")
            {
                using var branch = new Pen(Color.FromArgb(
                    Math.Clamp((int)(130 * pulse), 0, 160), secondary),
                    Math.Max(1f, thickness * 0.6f));
                for (int i = 3; i < segments; i += 6)
                {
                    float direction = Noise(i, n, t) >= 0 ? 1f : -1f;
                    g.DrawLine(branch, points[i],
                        new PointF(points[i].X +
                            normalX * 15f * direction,
                            points[i].Y + normalY * 15f * direction));
                }
            }
        }
    }

    private static void DrawGlitch(Graphics g, Point from, PointF current,
        float t, float pulse, BehaviorPreferences p,
        float mix, Color primary, Color secondary)
    {
        if (p.TransitGlitchStrength == 0) return;
        float strength = p.TransitGlitchStrength / 100f * mix;
        int fragments = Math.Clamp((int)((6 + p.TransitLineCount * 3) *
            strength * (p.TransitIntensity == "high" ? 1.4f :
                p.TransitIntensity == "low" ? 0.7f : 1f)), 1, 40);
        float dx = current.X - from.X, dy = current.Y - from.Y;
        float length = MathF.Max(1f, MathF.Sqrt(dx * dx + dy * dy));
        float nx = -dy / length, ny = dx / length;
        float displacement = 4f + 34f * strength;
        int alpha = Math.Clamp((int)((70 + 100 * pulse) * strength), 0, 200);

        using var trail = new Pen(Color.FromArgb(
            Math.Clamp((int)(105 * strength), 0, 170), primary),
            Math.Max(1f, p.TransitLineWidth));
        trail.DashPattern = new[] { 2f, 2.5f };
        g.DrawLine(trail, from, current);

        using var pixelA = new SolidBrush(Color.FromArgb(alpha, primary));
        using var pixelB = new SolidBrush(Color.FromArgb(alpha, secondary));
        using var scan = new Pen(Color.FromArgb(
            Math.Clamp((int)(110 * strength), 0, 160), secondary),
            Math.Max(1f, p.TransitLineWidth));

        for (int i = 0; i < fragments; i++)
        {
            float ratio = (i + 1f) / (fragments + 1f);
            float shift = Noise(i + 3, i * 0.37f, t) * displacement;
            float px = from.X + dx * ratio + nx * shift;
            float py = from.Y + dy * ratio + ny * shift;
            float barLength = 3f + 20f * strength *
                (0.2f + MathF.Abs(Noise(i, 6, t)));
            if (i % 3 == 0)
                g.DrawLine(scan, px - barLength, py,
                    px + barLength, py);
            else
                g.FillRectangle(i % 2 == 0 ? pixelA : pixelB,
                    px - barLength * 0.5f, py - 2f - (i % 3),
                    barLength, 2f + (i % 3));
        }

        // A tiny RGB-split cue at the traveling tip, not a screen flash.
        if (strength > 0.1f)
        {
            using var split = new Pen(Color.FromArgb(
                Math.Clamp((int)(140 * strength), 0, 180),
                secondary), Math.Max(1f, p.TransitLineWidth));
            float scatter = 3f + 9f * strength;
            g.DrawLine(split, current.X - scatter, current.Y - scatter,
                current.X + scatter, current.Y - scatter);
        }
    }


    // Capri Glitch is inspired by the uploaded reference's visual grammar:
    // thick neon ribbons, jagged polygonal shards, dark cuts and cyan sparks.
    // It is original procedural geometry (no copyrighted frames or textures).
    // Keep the entire effect near the route; never fill the screen or draw
    // bright white rectangles (the overlay is per-pixel transparent).
    private static void DrawCapriGlitch(Graphics g, Point from, PointF current,
        float t, float pulse, BehaviorPreferences p,
        Color primary, Color secondary)
    {
        float dx = current.X - from.X, dy = current.Y - from.Y;
        float distance = MathF.Sqrt(dx * dx + dy * dy);
        if (distance < 1f) return;

        float normalX = -dy / distance, normalY = dx / distance;
        float chaos = p.TransitGlitchStrength / 100f;
        float jitter = p.TransitJitter / 100f;
        int tick = Math.Clamp((int)(t * 24f), 0, 24);
        int ribbons = Math.Clamp(p.TransitLineCount / 2 + 2 +
            (p.TransitIntensity == "high" ? 1 : p.TransitIntensity == "low" ? -1 : 0),
            2, 6);
        float baseHalfWidth = Math.Clamp(
            6f + p.TransitLineWidth * 2.4f + chaos * 8f, 7f, 28f);
        float patternScale = p.TransitLinePattern switch {
            "clean" => 0.30f, "jagged" => 0.80f,
            "fractured" => 1.12f, "chaotic" => 1.38f,
            _ => 0.80f
        };
        float jitterRange = (5f + jitter * 13f + chaos * 9f) *
            patternScale;
        int alpha = Math.Clamp((int)(45 + 145 * (0.38f + 0.62f * pulse)),
            0, 195);
        const int segments = 9;

        // Bold, overlapping cut-out ribbons with a highly angular silhouette.
        // Vertices move in short deterministic glitch steps, not every pixel.
        for (int n = 0; n < ribbons; n++)
        {
            var top = new PointF[segments + 1];
            var bottom = new PointF[segments + 1];
            for (int i = 0; i <= segments; i++)
            {
                float u = i / (float)segments;
                float taper = MathF.Max(0.05f,
                    MathF.Sin(u * MathF.PI) * 0.85f + 0.14f);
                float layerShift = (n - (ribbons - 1) * 0.5f) * 6.8f;
                float noise = i == 0 || i == segments ? 0f :
                    Noise(i * 1.7f + n, n * 2f, tick * 0.15f) * jitterRange;
                float centerOffset = layerShift * taper + noise;
                float width = baseHalfWidth * taper *
                    (0.55f + 0.70f * MathF.Abs(Noise(i + 7, n + 2, tick)));
                float centerX = from.X + dx * u + normalX * centerOffset;
                float centerY = from.Y + dy * u + normalY * centerOffset;
                top[i] = new PointF(centerX + normalX * width,
                    centerY + normalY * width);
                bottom[i] = new PointF(centerX - normalX * width,
                    centerY - normalY * width);
            }

            var polygon = new PointF[(segments + 1) * 2];
            for (int i = 0; i <= segments; i++)
            {
                polygon[i] = top[i];
                polygon[polygon.Length - 1 - i] = bottom[i];
            }

            using var fill = new SolidBrush(Color.FromArgb(
                Math.Clamp(alpha - (n % 3) * 24, 55, 195),
                n % 3 == 1 ? secondary : primary));
            g.FillPolygon(fill, polygon);

            // Thin crack-like highlight; broad ribbons stay the main element.
            using var edge = new Pen(Color.FromArgb(
                Math.Clamp((int)(105 + 95 * pulse), 0, 200),
                n % 2 == 0 ? secondary : primary), 1.1f);
            g.DrawLines(edge, top);
        }

        // Sharp black shards / "void cuts" puncture the bright ribbons.
        // Confine these triangular regions to the moving path.
        using (var voidBrush = new SolidBrush(Color.FromArgb(180, 9, 9, 25)))
        {
            int cuts = Math.Clamp(2 + p.TransitLineCount / 2 +
                (int)(chaos * 3), 2, 8);
            for (int k = 0; k < cuts; k++)
            {
                float u = (k + 1f) / (cuts + 1f);
                float centerX = from.X + dx * u;
                float centerY = from.Y + dy * u;
                float side = k % 2 == 0 ? 1f : -1f;
                float spread = 7f + chaos * 21f;
                float shortDistance = MathF.Min(22f, distance / (cuts + 1f));
                var tip = new PointF(centerX + normalX * spread * side,
                    centerY + normalY * spread * side);
                var back = new PointF(centerX - dx / distance * shortDistance,
                    centerY - dy / distance * shortDistance);
                var ahead = new PointF(centerX + dx / distance * shortDistance,
                    centerY + dy / distance * shortDistance);
                g.FillPolygon(voidBrush, new[] { back, tip, ahead });
            }
        }

        // Cyan-like sparks derived from the selected secondary color.
        var sparkColor = Color.FromArgb(
            Math.Clamp((int)(secondary.R * 0.22f), 0, 255),
            Math.Clamp((int)(secondary.G * 0.72f + 60), 0, 255),
            Math.Clamp((int)(secondary.B * 0.48f + 110), 0, 255));
        using (var lightning = new Pen(Color.FromArgb(
            Math.Clamp((int)(95 + pulse * 120), 0, 215), sparkColor),
            Math.Max(1.2f, p.TransitLineWidth * 0.64f)))
        {
            float shift = (jitter * 12f + 6f);
            var arc = new PointF[7];
            for (int j = 0; j < arc.Length; j++)
            {
                float u = j / 6f;
                float bend = j is 0 or 6 ? 0f :
                    Noise(j * 2f, 8f, tick * 0.2f) * shift;
                arc[j] = new PointF(from.X + dx * u + normalX * bend,
                    from.Y + dy * u + normalY * bend);
            }
            g.DrawLines(lightning, arc);
        }

        // Scattered nonuniform pixel fragments, bounded in count and size.
        using var dustA = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(90 + 70 * pulse), 0, 170), secondary));
        using var dustB = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(60 + 95 * pulse), 0, 170), primary));
        int fragments = Math.Clamp((int)(8 + chaos * 20), 8, 28);
        for (int i = 0; i < fragments; i++)
        {
            float u = (i + 0.5f) / fragments;
            float separation = Noise(i, 16f, tick * 0.31f) *
                (18f + chaos * 28f);
            float x = from.X + dx * u + normalX * separation;
            float y = from.Y + dy * u + normalY * separation;
            float size = 1f + (i % 3) * 1.35f;
            g.FillRectangle(i % 2 == 0 ? dustA : dustB,
                x - size * 0.5f, y - size * 0.5f,
                size * (i % 5 == 0 ? 2.4f : 1f), size);
        }
    }

    private static void DrawBurst(Graphics g, Point center,
        Color color, float strength)
    {
        float power = Math.Clamp(strength, 0f, 1f);
        float radius = 5f + power * 16f;
        using var ring = new Pen(Color.FromArgb(
            Math.Clamp((int)(145 * power), 0, 175), color), 1.8f);
        using var centerBrush = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(195 * power), 0, 215), color));
        g.DrawEllipse(ring, center.X - radius, center.Y - radius,
            radius * 2f, radius * 2f);
        g.FillEllipse(centerBrush, center.X - 2.5f, center.Y - 2.5f,
            5f, 5f);
    }
}
