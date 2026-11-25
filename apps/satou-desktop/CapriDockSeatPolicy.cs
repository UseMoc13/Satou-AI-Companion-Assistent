using System;
using System.Drawing;

namespace Satou.Desktop;

// Store the initial seat in dock-local coordinates. Following the dock by
// the avatar's old *screen* center lets a dragged dock slide out from under
// Capri, or moves Capri toward a random new point on the dock.
internal static class CapriDockSeatPolicy
{
    // "dock" falls back to floating if the perch clip or dock support
    // is unavailable. "legacy" preserves the old falling behavior.
    internal static bool ValidRecallLanding(string? mode) =>
        mode is "dock" or "float" or "legacy";

    internal static bool TryRecallDockSeat(Rectangle dockBounds,
        Rectangle monitor, Size actor, int perchHeight, out Point location)
    {
        int center = dockBounds.Left + dockBounds.Width / 2;
        return CapriLandingGeometry.TrySeat(dockBounds, monitor, actor,
            perchHeight, center, out location);
    }

    // Keep the visible standing body hovering just above the dock.
    // Do not lock it to the dock: floating is independent of surface seats.
    internal static Point RecallFloatLocation(Rectangle support,
        Rectangle monitor, Size actor, int avatarHeight)
    {
        int left = Math.Clamp(support.Left + support.Width / 2 -
            actor.Width / 2, monitor.Left, Math.Max(monitor.Left,
            monitor.Right - actor.Width));
        int top = support.Top - 70 - actor.Height + avatarHeight / 2;
        top = Math.Clamp(top, monitor.Top - actor.Height / 3,
            Math.Max(monitor.Top - actor.Height / 3,
                monitor.Bottom - actor.Height * 2 / 3));
        return new Point(left, top);
    }

    internal static int LocalCenterX(Rectangle support, Point seatedLocation,
        int actorWidth) => seatedLocation.X + actorWidth / 2 - support.Left;

    internal static bool TryFollow(Rectangle support, Rectangle monitor,
        Size actor, int displayHeight, int localCenterX, out Point position) =>
        CapriLandingGeometry.TrySeat(support, monitor, actor, displayHeight,
            support.Left + localCenterX, out position);

    internal static bool RecentlyMoved(long lastMovedAt, long now) =>
        lastMovedAt >= 0 && now >= lastMovedAt && now - lastMovedAt <= 650;

    // During a dock layout/DPI transition the ledge may briefly fail
    // geometry checks; never reset an attached seated avatar to (0,0).
    internal static Point Translate(Point current, Rectangle previous,
        Rectangle currentSupport) => previous.IsEmpty
            ? current
            : new Point(current.X + currentSupport.Left - previous.Left,
                current.Y + currentSupport.Top - previous.Top);
}
