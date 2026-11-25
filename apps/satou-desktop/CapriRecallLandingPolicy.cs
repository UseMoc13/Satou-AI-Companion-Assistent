using System;
using System.Drawing;

namespace Satou.Desktop;

// A pure decision layer. Recall is an explicit avatar action; never attach
// to a window or create a surface without validated geometry and an art clip.
internal static class CapriRecallLandingPolicy
{
    internal const string Normal = "normal";
    internal const string Floating = "floating";
    internal const string Dock = "dock";
    internal const string Hybrid = "hybrid";

    internal static bool ValidMode(string? mode) =>
        mode is Normal or Floating or Dock or Hybrid;

    internal static string Effective(string? mode, bool physicsActive,
        bool dockVisible, bool perchClipAvailable, double random01 = 0.5)
    {
        if (!physicsActive || !ValidMode(mode)) return Normal;
        if (mode == Hybrid)
            mode = random01 < 0.5 ? Floating : Dock;
        if (mode == Dock)
            return dockVisible && perchClipAvailable ? Dock : Floating;
        return mode!;
    }

    internal static bool TryDockSeat(Rectangle dockBounds, Rectangle monitor,
        Size avatar, int perchHeight, out Point location,
        out int localCenterX)
    {
        localCenterX = 0;
        location = Point.Empty;
        if (!CapriDockSeatPolicy.TryFollow(dockBounds, monitor, avatar,
            perchHeight, dockBounds.Width / 2, out location))
            return false;
        localCenterX = CapriDockSeatPolicy.LocalCenterX(
            dockBounds, location, avatar.Width);
        return true;
    }

    // Float near the top of the dock, rather than at an unrelated side
    // spawn point. Clamped within the selected monitor's working region.
    internal static Point FloatingAboveDock(Rectangle dockBounds,
        Rectangle workingArea, Size actor)
    {
        if (dockBounds.IsEmpty || workingArea.IsEmpty ||
            actor.Width <= 0 || actor.Height <= 0)
            return Point.Empty;
        int left = Math.Clamp(dockBounds.Left + dockBounds.Width / 2 -
            actor.Width / 2, workingArea.Left,
            Math.Max(workingArea.Left, workingArea.Right - actor.Width));
        // The avatar canvas has a large transparent upper margin; keep
        // its visible lower body a short distance above the dock.
        int top = Math.Clamp(dockBounds.Top - actor.Height - 12,
            workingArea.Top - actor.Height / 3,
            Math.Max(workingArea.Top - actor.Height / 3,
                workingArea.Bottom - actor.Height));
        return new Point(left, top);
    }
}
