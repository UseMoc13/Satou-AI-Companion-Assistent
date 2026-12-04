using System;
using System.Drawing;

namespace Satou.Desktop;

// Explicit drag-drop proximity only. No pixel sampling, icon names, or
// file-system access; used on mouse release, never for random ambient motion.
internal static class CapriDropContactPolicy
{
    internal static bool OnDesktopIcon(Rectangle icon, Rectangle visibleBody,
        Point pointer)
    {
        if (icon.Width < 16 || icon.Height < 8 || visibleBody.IsEmpty)
            return false;
        var contact = Rectangle.Inflate(icon, 12, 16);
        // Allow either a deliberate pointer drop onto the icon or the
        // visible Capri torso overlapping it. Transparent form padding
        // alone is never enough to trigger an unrelated desktop seat.
        return contact.Contains(pointer) ||
            Rectangle.Intersect(icon, visibleBody).Width >= 8 &&
            Rectangle.Intersect(icon, visibleBody).Height >= 8;
    }
}
