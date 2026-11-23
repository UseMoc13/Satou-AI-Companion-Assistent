using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

/// <summary>
/// UI-R4: one deterministic, original burst silhouette per radial category.
/// Geometry is shared by the painter and polygon hit-testing; cosmetic hover
/// extension never expands the clickable area. No tool or gesture logic here.
/// </summary>
internal static class PersonaShatterGeometry
{
    private static readonly float[][] Extensions =
    {
        new float[] { -8, 18, 35, 76, 24, 12, -10 }, // POSE
        new float[] { -9, 25, 67, 39, 85, 18, -8 },  // TOOLS
        new float[] { -10, 30, 31, 70, 39, 12, -9 }, // PLAN
        new float[] { -9, 25, 66, 34, 60, 16, -10 }, // CHAT
        new float[] { -8, 13, 52, 82, 32, 23, -10 }, // CHARACTER
        new float[] { -10, 26, 42, 62, 21, 22, -9 } // SETTINGS
    };

    // Each array is in sector-angle order. ±2.5° gap between categories
    // makes the panel boundaries distinguishable and creates real cancel
    // gutters. Tall, uneven outer vertices break the round pie silhouette.
    private static readonly float[] Angles = { 2.5f, 8f, 16f, 27f, 37f, 49f, 57.5f };

    private static PointF Polar(PointF center, float radius, float degree)
    {
        double theta = Math.PI * degree / 180.0;
        return new PointF(center.X + radius * (float)Math.Cos(theta),
            center.Y + radius * (float)Math.Sin(theta));
    }

    internal static GraphicsPath CreateSlice(PointF center, int innerRadius,
        int outerRadius, float scale, int index, float hoverExtension = 0)
    {
        if ((uint)index >= 6) throw new ArgumentOutOfRangeException(nameof(index));
        if (innerRadius < 1 || outerRadius <= innerRadius || scale <= 0)
            throw new ArgumentOutOfRangeException(nameof(outerRadius));

        float start = -120f + index * 60f;
        var contour = new List<PointF>(24);
        for (int i = 0; i < Angles.Length; i++)
        {
            float radius = outerRadius +
                Extensions[index][i] * scale + Math.Max(0f, hoverExtension);
            contour.Add(Polar(center, radius, start + Angles[i]));
        }

        // Return along a finely segmented inner arc. It keeps the character
        // in a transparent hole, even though the outer silhouette is jagged.
        // A polygon (rather than an annular arithmetic hit test) is used for
        // both painting and interaction.
        const int innerArcSteps = 16;
        for (int i = 0; i <= innerArcSteps; i++)
        {
            float angle = start + Angles[^1] -
                (Angles[^1] - Angles[0]) * i / innerArcSteps;
            contour.Add(Polar(center, innerRadius + 6f * scale, angle));
        }
        var path = new GraphicsPath(FillMode.Winding);
        path.AddPolygon(contour.ToArray());
        return path;
    }

    internal static int HitTest(PointF point, GraphicsPath[] shapes)
    {
        // In-sector only. The center, gaps, unpainted outer corners, and
        // decorative shards are cancel zones; no nearest-sector fallback.
        for (int i = 0; i < shapes.Length; i++)
            if (shapes[i].IsVisible(point)) return i;
        return -1;
    }
}
