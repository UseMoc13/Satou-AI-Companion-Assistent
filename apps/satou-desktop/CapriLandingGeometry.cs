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

    // Icon and dock are narrower than application windows. Use the native
    // seated hip anchor without changing the 196x384 Capri perch clip.
    internal static bool TrySeat(Rectangle ledge, Rectangle screen, Size actor,
        int displayHeight, int centerX, out Point location)
    {
        location = Point.Empty;
        if (ledge.Width < 28 || ledge.Height < 8 ||
            actor.Width < 1 || actor.Height < 1 ||
            !ledge.IntersectsWith(screen) || screen.Width < actor.Width) return false;
        int center = Math.Clamp(centerX, ledge.Left + 10, ledge.Right - 10);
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
