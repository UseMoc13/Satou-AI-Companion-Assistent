using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

internal static class DockTransitFx
{
    // Procedural electric/glitch overlay. All coordinates are local to
    // the overlay; deterministic jitter changes as the progress advances.
    internal static void Draw(Graphics g, Point from, Point to, float progress,
        string style, string intensity, Color primary, Color secondary)
    {
        if (style is not ("electric" or "glitch") ||
            !DockTransitPolicy.ValidIntensity(intensity)) return;
        float t = Math.Clamp(progress, 0f, 1f);
        int count = intensity switch { "low" => 1, "high" => 4, _ => 2 };
        float power = MathF.Sin(t * MathF.PI);
        var current = DockTransitPolicy.Position(from, to, t);
        g.SmoothingMode = SmoothingMode.AntiAlias;

        if (style == "electric")
        {
            for (int n = 0; n < count; n++)
            {
                using var outer = new Pen(Color.FromArgb(
                    Math.Clamp((int)(100 * (0.25f + power)), 0, 220),
                    primary), 3.7f);
                using var core = new Pen(Color.FromArgb(
                    Math.Clamp((int)(215 * (0.2f + power)), 0, 255),
                    n % 2 == 0 ? secondary : Color.WhiteSmoke), 1.3f);
                var points = new PointF[11];
                float dx = current.X - from.X, dy = current.Y - from.Y;
                float length = MathF.Max(1f, MathF.Sqrt(dx * dx + dy * dy));
                for (int i = 0; i < points.Length; i++)
                {
                    float ratio = i / 10f;
                    float noise = i is 0 or 10 ? 0f :
                        MathF.Sin(i * 8.31f + n * 11.47f + t * 37f) *
                        (4f + 6f * power);
                    points[i] = new PointF(from.X + dx * ratio -
                        dy / length * noise,
                        from.Y + dy * ratio + dx / length * noise);
                }
                g.DrawLines(outer, points);
                g.DrawLines(core, points);
            }
        }
        else
        {
            using var pen = new Pen(Color.FromArgb(210, primary), 2f) {
                DashPattern = new[] { 3f, 2f }
            };
            g.DrawLine(pen, from, Point.Round(current));
            for (int i = 0; i < 3 * count; i++)
            {
                float fraction = (i + 1f) / (3f * count + 1);
                var p = DockTransitPolicy.Position(from, to, fraction * t);
                int offset = (int)(MathF.Sin(i * 9.17f + t * 41f) * 12);
                using var square = new SolidBrush(Color.FromArgb(145, secondary));
                g.FillRectangle(square, p.X + offset, p.Y - offset,
                    3f + (i % 3), 2f + (i % 4));
            }
        }
        DrawBurst(g, from, primary, (1f - t) * 0.65f + power * 0.2f);
        DrawBurst(g, Point.Round(current), secondary, t * 0.7f + power * 0.25f);
    }

    private static void DrawBurst(Graphics g, Point center, Color color,
        float strength)
    {
        float r = 6f + Math.Max(0f, strength) * 17f;
        using var halo = new Pen(Color.FromArgb(
            Math.Clamp((int)(160 * strength), 0, 220), color), 2f);
        g.DrawEllipse(halo, center.X - r, center.Y - r, 2 * r, 2 * r);
        using var core = new SolidBrush(Color.FromArgb(
            Math.Clamp((int)(220 * strength), 0, 255), color));
        g.FillEllipse(core, center.X - 3, center.Y - 3, 6, 6);
    }
}
