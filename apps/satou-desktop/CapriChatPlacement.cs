using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure geometry: overlay windows must follow Capri without moving the sprite
// or covering the nearby taskbar. Source bounds are monitor-relative screen px.
internal static class CapriChatPlacement
{
    // Hover is deliberately BELOW Capri by default, just 4px from the
    // visual host's bounds. Only choose above when the monitor taskbar/
    // working-area boundary makes the preferred bottom position impossible.
    // Other UI (composer) may retain its own spacing through the gap arg.
    internal static Point Hover(Rectangle avatar, Size overlay, Rectangle workArea,
        int gap = 4)
    {
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int below = avatar.Bottom + gap;
        int above = avatar.Top - overlay.Height - gap;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        bool canAbove = above >= workArea.Top;
        int preferred = canBelow ? below : canAbove ? above :
            workArea.Bottom - overlay.Height;
        int y = Math.Clamp(preferred, workArea.Top,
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
