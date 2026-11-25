using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure geometry: overlay windows must follow Capri without moving the sprite
// or covering the nearby taskbar. Source bounds are monitor-relative screen px.
internal static class CapriChatPlacement
{
    internal static Point Hover(Rectangle avatar, Size overlay, Rectangle workArea,
        int gap = 10)
    {
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int above = avatar.Top - overlay.Height - gap;
        int below = avatar.Bottom + gap;
        bool canAbove = above >= workArea.Top;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        int y = canAbove ? above : canBelow ? below
            : Math.Clamp(above, workArea.Top,
                Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        return new Point(x, y);
    }

    internal static Point Composer(Rectangle avatar, Size overlay,
        Rectangle workArea) => Hover(avatar, overlay, workArea, 12);

    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea)
    {
        const int gap = 12;
        int right = avatar.Right + gap;
        int left = avatar.Left - overlay.Width - gap;
        int x = right + overlay.Width <= workArea.Right ? right :
            left >= workArea.Left ? left : Math.Clamp(right, workArea.Left,
                Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int y = Math.Clamp(avatar.Top - overlay.Height / 4,
            workArea.Top, Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        return new Point(x, y);
    }
}
