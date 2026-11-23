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
    // UI-R4C: two deliberately compact, asymmetric three-card fans.
    // The order is authoritative: POSE, TOOLS, PLAN, CHAT, CHARACTER,
    // SETTINGS. Left: POSE / SETTINGS / CHARACTER. Right: TOOLS /
    // PLAN / CHAT. All coordinates are authored at 100% / 95px hole;
    // use an X-axis radius correction for larger/smaller avatar sprites.
    // Unlike an orbit, these are explicit local X,Y coordinates.
    private static readonly PointF[] CardCenters = {
        new(-175f, -95f),  // POSE        left / upper
        new( 175f, -95f),  // TOOLS       right / upper
        new( 202f,  -2f),  // PLAN        right / middle
        new( 177f,  95f),  // CHAT        right / lower
        new(-183f,  95f),  // CHARACTER   left / lower
        new(-206f,  -3f)   // SETTINGS    left / middle
    };
    private static readonly float[] CardWidths =
        { 157f, 164f, 157f, 150f, 193f, 176f };
    private static readonly float[] CardHeights =
        { 47f, 50f, 50f, 46f, 51f, 48f };
    // Top rows angle toward center, middle almost horizontal, bottom
    // rows angle back up toward the burst: two compact paper fans.
    private static readonly float[] CardTilts =
        { 21f, -21f, -2f, 20f, -20f, 2f };

    internal static PersonaBurstCard GetCard(PointF center,
        int avatarClearRadius, float scale, int index)
    {
        if ((uint)index >= CardCenters.Length)
            throw new ArgumentOutOfRangeException(nameof(index));
        if (avatarClearRadius < 1 || scale <= 0)
            throw new ArgumentOutOfRangeException(nameof(scale));

        var card = CardCenters[index];
        float radiusAdjustment = avatarClearRadius - 95f * scale;
        float signedOffset = card.X < 0 ? -radiusAdjustment : radiusAdjustment;
        return new PersonaBurstCard(
            new PointF(
                center.X + card.X * scale + signedOffset,
                center.Y + card.Y * scale),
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
        // The fans sit close together; keep hover expansion restrained
        // so adjacent card silhouettes remain legible.
        float dx = (card.Center.X - center.X) * (.022f * ease);
        float dy = (card.Center.Y - center.Y) * (.022f * ease);
        return card with {
            Center = new PointF(card.Center.X + dx, card.Center.Y + dy),
            Width = card.Width * (1f + .06f * ease),
            Height = card.Height * (1f + .05f * ease)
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
