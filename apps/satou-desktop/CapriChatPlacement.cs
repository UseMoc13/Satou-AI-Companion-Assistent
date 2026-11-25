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
        Rectangle workArea)
    {
        const int gap = 6;
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int above = avatar.Top - overlay.Height - gap;
        int below = avatar.Bottom + gap;
        bool canAbove = above >= workArea.Top;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        int preferredY = canAbove ? above : canBelow ? below :
            Math.Clamp(above, workArea.Top,
                Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        int y = Math.Clamp(preferredY, workArea.Top,
            Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        return new Point(x, y);
    }
}
