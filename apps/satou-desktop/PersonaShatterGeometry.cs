using System;
using System.Drawing;
using System.Drawing.Drawing2D;

namespace Satou.Desktop;

/// <summary>
/// UI-R4B: six free-floating die-cut title cards, NOT six ring sectors.
/// Positions, proportions and rotations are intentionally irregular,
/// like printed action labels thrown out by a central visual explosion.
/// Geometry also defines the actual pointer targets. Nothing here grants
/// a tool permission or reaches outside the local desktop UI.
/// </summary>
internal readonly record struct PersonaBurstCard(
    PointF Center, float Width, float Height, float TiltDegrees, int Index);

internal static class PersonaShatterGeometry
{
    // No arcs, continuous annulus, or evenly sized radial wedges.
    // Independent cards can be moved and tilted without changing a sector.
    // Keep category ordering compatible with AvatarRadialPolicy.Sectors.
    private static readonly float[] CardDirections =
        { -114f, -47f, 5f, 78f, 140f, 205f };
    private static readonly float[] CardOffsets =
        { 91f, 106f, 112f, 111f, 124f, 110f };
    private static readonly float[] CardWidths =
        { 154f, 164f, 156f, 143f, 200f, 171f };
    private static readonly float[] CardHeights =
        { 49f, 52f, 53f, 46f, 52f, 49f };
    private static readonly float[] CardTilts =
        { -12f, 28f, -16f, 13f, -22f, 24f };

    private static PointF Polar(PointF center, float radius, float degrees)
    {
        double radians = Math.PI * degrees / 180;
        return new PointF(
            center.X + radius * (float)Math.Cos(radians),
            center.Y + radius * (float)Math.Sin(radians));
    }

    internal static PersonaBurstCard GetCard(PointF center,
        int avatarClearRadius, float scale, int index)
    {
        if ((uint)index >= CardDirections.Length)
            throw new ArgumentOutOfRangeException(nameof(index));
        if (avatarClearRadius < 1 || scale <= 0)
            throw new ArgumentOutOfRangeException(nameof(scale));

        return new PersonaBurstCard(
            Polar(center, avatarClearRadius + CardOffsets[index] * scale,
                CardDirections[index]),
            CardWidths[index] * scale,
            CardHeights[index] * scale,
            CardTilts[index], index);
    }

    internal static PersonaBurstCard Offset(PersonaBurstCard card,
        float deltaX, float deltaY) => card with {
            Center = new PointF(card.Center.X + deltaX,
                card.Center.Y + deltaY)
        };

    internal static PersonaBurstCard Hover(PersonaBurstCard card,
        PointF center, float ease)
    {
        ease = Math.Clamp(ease, 0f, 1f);
        float dx = (card.Center.X - center.X) * (.037f * ease);
        float dy = (card.Center.Y - center.Y) * (.037f * ease);
        return card with {
            Center = new PointF(card.Center.X + dx, card.Center.Y + dy),
            Width = card.Width * (1f + .10f * ease),
            Height = card.Height * (1f + .08f * ease)
        };
    }

    internal static PointF TransformPoint(PersonaBurstCard card,
        float localX, float localY)
    {
        double radians = Math.PI * card.TiltDegrees / 180.0;
        float cosine = (float)Math.Cos(radians);
        float sine = (float)Math.Sin(radians);
        return new PointF(
            card.Center.X + localX * cosine - localY * sine,
            card.Center.Y + localX * sine + localY * cosine);
    }

    internal static GraphicsPath CreatePlate(PersonaBurstCard card)
    {
        float w = card.Width, h = card.Height;
        // Irregular clipped paper corners rather than a rectangle or
        // circle; six cards share an aesthetic, not a radial silhouette.
        var points = new[] {
            TransformPoint(card, -.52f * w + .15f * h, -.49f * h),
            TransformPoint(card,  .42f * w, -.55f * h),
            TransformPoint(card,  .53f * w, -.33f * h),
            TransformPoint(card,  .48f * w,  .43f * h),
            TransformPoint(card, -.45f * w,  .56f * h),
            TransformPoint(card, -.54f * w,  .13f * h)
        };
        var path = new GraphicsPath(FillMode.Winding);
        path.AddPolygon(points);
        return path;
    }

    internal static int HitTest(PointF pointer, GraphicsPath[] cards,
        PointF avatarCenter, float avatarClearRadius)
    {
        float dx = pointer.X - avatarCenter.X;
        float dy = pointer.Y - avatarCenter.Y;
        // Match the visually protected avatar core: a card accidentally
        // grazing the core is never an actionable transparent pixel.
        if (dx * dx + dy * dy < avatarClearRadius * avatarClearRadius)
            return -1;

        // Render order is 0..5, so the most recently drawn card wins
        // wherever two foreground stickers overlap.
        for (int i = cards.Length - 1; i >= 0; --i)
            if (cards[i].IsVisible(pointer)) return i;
        return -1;
    }
}
