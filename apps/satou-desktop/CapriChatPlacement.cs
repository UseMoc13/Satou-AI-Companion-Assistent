using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure geometry: overlay windows must follow Capri without moving the sprite
// or covering the nearby taskbar. Source bounds are monitor-relative screen px.
internal static class CapriChatPlacement
{
    // Avatar input is the actual visible sprite bounds, not the large
    // transparent WinForms window. Keep consistent 12px clearance above
    // OR below all three native pose families, including at the taskbar.
    // Composer retains its independent gap parameter.
    internal static Point Hover(Rectangle avatar, Size overlay, Rectangle workArea,
        int gap = 12, int aboveInset = -12)
    {
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int below = avatar.Bottom + gap;
        int above = avatar.Top - overlay.Height + aboveInset;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        bool canAbove = above >= workArea.Top;
        int preferred = canBelow ? below : canAbove ? above :
            workArea.Bottom - overlay.Height;
        int y = Math.Clamp(preferred, workArea.Top,
            Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        return new Point(x, y);
    }

    internal static Point Composer(Rectangle avatar, Size overlay,
        Rectangle workArea) => Hover(avatar, overlay, workArea, 12, -12);

    // C4.1 square speech bubble sits ABOVE the visual sprite, with the
    // centered downward-pointing tail aimed at Capri. Near the top of a
    // monitor it drops BELOW the sprite rather than becoming a side panel.
    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea) => Answer(avatar, overlay, workArea, Rectangle.Empty);

    // Account for the separate 3-button hover bar. Near the taskbar BOTH
    // surfaces otherwise choose the same space above Capri and overlap.
    // First lift the bubble above the toolbar; if that is screen-clipped,
    // place it beside the bar rather than painting through its controls.
    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle hoverReserved) =>
        Answer(avatar, overlay, workArea, hoverReserved, "above", 6);

    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle hoverReserved,
        string preferredSide, int gap)
    {
        gap = Math.Clamp(gap, 2, 30);
        int maxX = Math.Max(workArea.Left, workArea.Right - overlay.Width);
        int maxY = Math.Max(workArea.Top, workArea.Bottom - overlay.Height);
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, maxX);
        int above = avatar.Top - overlay.Height - gap;
        int below = avatar.Bottom + gap;
        bool canAbove = above >= workArea.Top;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        int desiredY = preferredSide == "below"
            ? (canBelow ? below : canAbove ? above
                : Math.Clamp(below, workArea.Top, maxY))
            : (canAbove ? above : canBelow ? below
                : Math.Clamp(above, workArea.Top, maxY));
        var result = new Point(x, Math.Clamp(desiredY, workArea.Top, maxY));

        if (hoverReserved.IsEmpty ||
            !new Rectangle(result, overlay).IntersectsWith(hoverReserved))
            return result;

        // Preserve above-avatar priority and keep a visible breathing gap.
        int raised = hoverReserved.Top - overlay.Height - 10;
        if (raised >= workArea.Top)
            return new Point(x, raised);

        int sideLeft = hoverReserved.Left - overlay.Width - 10;
        int sideRight = hoverReserved.Right + 10;
        if (sideLeft >= workArea.Left)
            return new Point(sideLeft,
                Math.Clamp(hoverReserved.Top - overlay.Height / 2,
                    workArea.Top, maxY));
        if (sideRight <= maxX)
            return new Point(sideRight,
                Math.Clamp(hoverReserved.Top - overlay.Height / 2,
                    workArea.Top, maxY));

        // Worst case, keep the bubble inside the work area without covering
        // the hover bar as much as possible. A short screen may not fit both.
        int fallbackY = Math.Clamp(hoverReserved.Bottom + 10,
            workArea.Top, maxY);
        return new Point(x, fallbackY);
    }
}
