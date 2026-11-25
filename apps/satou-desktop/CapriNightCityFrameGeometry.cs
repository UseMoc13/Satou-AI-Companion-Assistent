using System;
using System.Drawing;

namespace Satou.Desktop;

// Stateless layout for Night City chamfered frames. Each paint/repaint gets
// points based on the CURRENT bounds; a resized frame must never reuse
// its previous bottom/right edge or retain earlier painted chamfers.
internal static class CapriNightCityFrameGeometry
{
    // Native clipped child regions can preserve previous chamfer-border
    // pixels when the WinForms panel grows repeatedly. Capri paints its
    // chamfer on a cleared rectangle; Satou's legacy rounded control retains
    // its earlier region behavior.
    internal static bool RequiresNativeChildRegion(bool nightCityTheme) =>
        !nightCityTheme;

    internal static Point[] ChamferPoints(Rectangle bounds, int requestedCut)
    {
        if (bounds.Width <= 1 || bounds.Height <= 1)
            return Array.Empty<Point>();

        int left = bounds.Left, top = bounds.Top;
        int right = bounds.Right - 1, bottom = bounds.Bottom - 1;
        int cut = Math.Clamp(requestedCut, 0,
            Math.Min((right - left) / 2, (bottom - top) / 2));
        return new[]
        {
            new Point(left + cut, top),
            new Point(right - cut, top),
            new Point(right, top + cut),
            new Point(right, bottom - cut),
            new Point(right - cut, bottom),
            new Point(left + cut, bottom),
            new Point(left, bottom - cut),
            new Point(left, top + cut),
        };
    }
}
