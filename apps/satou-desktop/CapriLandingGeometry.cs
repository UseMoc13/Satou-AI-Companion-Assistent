using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure ledge geometry for small desktop icons, dock and taskbar. No OS access.
internal static class CapriLandingGeometry
{
    internal static bool CrossesTop(Rectangle ledge, int centerX,
        int previousFeet, int nextFeet, int inset = 0) =>
        ledge.Width > 0 && ledge.Height > 0 &&
        nextFeet >= previousFeet &&
        centerX >= ledge.Left + inset && centerX < ledge.Right - inset &&
        ledge.Top + 3 >= previousFeet && ledge.Top - 3 <= nextFeet;

    // Bounded swept AABB: the standing sprite's visible body is not a single
    // pixel at form-center. A support crossed by ANY meaningful horizontal
    // portion of the sprite can receive the native perch pose.
    internal static bool CrossesTop(Rectangle ledge, Rectangle body,
        int previousFeet, int nextFeet, int startingTolerance = 12)
    {
        if (ledge.Width <= 0 || ledge.Height <= 0 || body.Width <= 0 ||
            nextFeet < previousFeet) return false;
        int overlap = Math.Min(body.Right, ledge.Right) -
            Math.Max(body.Left, ledge.Left);
        // Narrow desktop-icon edges need only a small visible-body overlap.
        int required = Math.Min(8, Math.Min(body.Width, ledge.Width));
        // +/- 12px allows transparent idle feet and screen DPI rounding.
        return overlap >= required &&
            // High desktop folders need a wider *fresh release only*
            // tolerance because the standing form includes transparent feet.
            // Callers keep ordinary falling at 12px.
            ledge.Top >= previousFeet - Math.Clamp(startingTolerance, 0, 192) &&
            ledge.Top <= nextFeet + 12;
    }

    // Icon and dock are narrower than application windows. Use the native
    // seated hip anchor without changing the 196x384 Capri perch clip.
    internal static bool TrySeat(Rectangle ledge, Rectangle screen, Size actor,
        int displayHeight, int centerX, out Point location,
        int edgePadding = -1)
    {
        location = Point.Empty;
        if (ledge.Width < 28 || ledge.Height < 8 ||
            actor.Width < 1 || actor.Height < 1 ||
            !ledge.IntersectsWith(screen) || screen.Width < actor.Width) return false;
        // Keep the visible perched body near the ledge instead of letting
        // a transparent form's center hang far outside window/icon edges.
        // Small icons clamp naturally to their midpoint.
        int visualPadding = edgePadding >= 0
            ? Math.Min(ledge.Width / 2, Math.Clamp(edgePadding, 0, 100))
            : Math.Min(ledge.Width / 2,
                Math.Max(10, (int)Math.Round(displayHeight * .24)));
        int center = Math.Clamp(centerX,
            ledge.Left + visualPadding, ledge.Right - visualPadding);
        int left = Math.Clamp(center - actor.Width / 2,
            screen.Left - actor.Width / 3, screen.Right - actor.Width * 2 / 3);
        int top = ledge.Top - CompanionScenePolicy.SurfaceAnchorOffset(actor, displayHeight);
        // At least part of the character's body must remain visible.
        if (top + actor.Height <= screen.Top + 16 ||
            top >= screen.Bottom - 30) return false;
        location = new Point(left, top);
        return true;
    }

    internal static Rectangle VisibleBody(Rectangle actor, int displayHeight)
    {
        int visibleWidth = Math.Max(12, (int)Math.Round(displayHeight * 0.45));
        int visibleHeight = Math.Max(24, (int)Math.Round(displayHeight * .72));
        return new Rectangle(actor.Left + actor.Width / 2 - visibleWidth / 2,
            actor.Bottom - visibleHeight - 7, visibleWidth, visibleHeight);
    }

    // Only a significant overlap with the actually rendered body counts
    // as an obstruction. Merely opening/focusing another window does not.
    internal static bool MeaningfullyCovered(Rectangle actorBody,
        Rectangle[] occluders, double threshold = 0.18)
    {
        if (actorBody.Width <= 0 || actorBody.Height <= 0 ||
            !double.IsFinite(threshold)) return false;
        double area = (double)actorBody.Width * actorBody.Height;
        double covered = 0;
        foreach (Rectangle clip in occluders)
        {
            Rectangle intersection = Rectangle.Intersect(actorBody, clip);
            if (intersection.Width < 10 || intersection.Height < 10)
                continue;
            covered += (double)intersection.Width * intersection.Height;
            // Accumulated overlap is bounded by body area (conservative).
            if (covered / area >= Math.Clamp(threshold, 0.01, 1.0))
                return true;
        }
        return false;
    }

    internal static bool Occluded(Rectangle actorBody,
        Rectangle[] occluders, int minPixels = 12)
    {
        if (actorBody.IsEmpty) return false;
        foreach (var clip in occluders)
        {
            Rectangle overlap = Rectangle.Intersect(actorBody, clip);
            if (overlap.Width >= minPixels && overlap.Height >= minPixels)
                return true;
        }
        return false;
    }
}
