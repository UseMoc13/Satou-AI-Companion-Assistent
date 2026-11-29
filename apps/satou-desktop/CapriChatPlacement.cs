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
        int gap = 12, int aboveInset = -12, Rectangle dockObstacle = default)
    {
        int x = Math.Clamp(avatar.Left + (avatar.Width - overlay.Width) / 2,
            workArea.Left, Math.Max(workArea.Left, workArea.Right - overlay.Width));
        int below = avatar.Bottom + gap;
        int above = avatar.Top - overlay.Height + aboveInset;
        bool canBelow = below + overlay.Height <= workArea.Bottom;
        bool canAbove = above >= workArea.Top;
        // C4.3: the dock is a visible control, NOT extra available space.
        // Even if BELOW fits the monitor, it must not cover the dock.
        bool ClearDock(Point point) =>
            dockObstacle.IsEmpty ||
            !new Rectangle(point, overlay).IntersectsWith(dockObstacle);
        if (canBelow && ClearDock(new Point(x, below)))
            return new Point(x, below);
        if (canAbove && ClearDock(new Point(x, above)))
            return new Point(x, above);

        // C4.2 fallback extends to cases where the dock blocks both normal
        // positions. Only use sides fully fitting the work area AND dock.
        if (overlay.Width > 0 && overlay.Height > 0 &&
            overlay.Width <= workArea.Width &&
            overlay.Height <= workArea.Height)
        {
            int centeredY = Math.Clamp(
                avatar.Top + (avatar.Height - overlay.Height) / 2,
                workArea.Top, workArea.Bottom - overlay.Height);
            int left = avatar.Left - overlay.Width - gap;
            int right = avatar.Right + gap;
            var leftPoint = new Point(left, centeredY);
            var rightPoint = new Point(right, centeredY);
            if (left >= workArea.Left &&
                left + overlay.Width <= workArea.Right &&
                ClearDock(leftPoint))
                return leftPoint;
            if (right >= workArea.Left &&
                right + overlay.Width <= workArea.Right &&
                ClearDock(rightPoint))
                return rightPoint;
        }

        // Completely constrained screen: keep the window reachable instead
        // of moving it offscreen. Never claim zero overlap is possible here.
        int preferred = canBelow ? below : canAbove ? above :
            workArea.Bottom - overlay.Height;
        int y = Math.Clamp(preferred, workArea.Top,
            Math.Max(workArea.Top, workArea.Bottom - overlay.Height));
        return new Point(x, y);
    }

    internal static Point Composer(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle dockObstacle = default) =>
        Hover(avatar, overlay, workArea, 12, -12, dockObstacle);

    // C5.2: never cover Capri just because the preferred vertical edge is
    // blocked. Prefer ABOVE, then a fully-fitting LEFT/RIGHT side bubble,
    // and use BELOW only when neither side is available. Explicit "below"
    // setting reverses vertical preference but still gets side fallback.
    // Coordinates refer to visible sprite-alpha bounds, not the form HWND.
    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea) => Answer(avatar, overlay, workArea,
            Rectangle.Empty);

    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle hoverReserved) =>
        Answer(avatar, overlay, workArea, hoverReserved, "above", 6);

    // Preserve the old Point-only API for callers and smoke tests.
    // The speech bubble additionally uses the explicit direction chosen
    // by the placement algorithm; inferring a direction from a reflowed
    // bounding box can leave a side bubble with a downward tail.
    internal readonly record struct AnswerLayout(Point Location, CapriBubbleTail Tail);

    internal static Point Answer(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle hoverReserved,
        string preferredSide, int gap) =>
        AnswerWithTail(avatar, overlay, workArea, hoverReserved,
            preferredSide, gap).Location;

    internal static AnswerLayout AnswerWithTail(Rectangle avatar, Size overlay,
        Rectangle workArea, Rectangle hoverReserved,
        string preferredSide, int gap)
    {
        gap = Math.Clamp(gap, 2, 30);
        int maxX = Math.Max(workArea.Left, workArea.Right - overlay.Width);
        int maxY = Math.Max(workArea.Top, workArea.Bottom - overlay.Height);
        int centerX = avatar.Left + (avatar.Width - overlay.Width) / 2;
        int centerY = avatar.Top + (avatar.Height - overlay.Height) / 2;
        int x = Math.Clamp(centerX, workArea.Left, maxX);
        int above = avatar.Top - overlay.Height - gap;
        int below = avatar.Bottom + gap;
        bool canAbove = above >= workArea.Top;
        bool canBelow = below + overlay.Height <= workArea.Bottom;

        bool Clear(Point point) =>
            hoverReserved.IsEmpty ||
            !new Rectangle(point, overlay).IntersectsWith(hoverReserved);

        // Side placement requires the WHOLE bubble to fit, horizontally and
        // vertically. Avoid placing an "almost fitting" bubble on top of
        // Capri. Default to left; use right when the left edge is blocked.
        bool TrySide(out AnswerLayout side)
        {
            int y = Math.Clamp(centerY, workArea.Top, maxY);
            int left = avatar.Left - overlay.Width - gap;
            int right = avatar.Right + gap;
            var leftPoint = new Point(left, y);
            var rightPoint = new Point(right, y);
            if (left >= workArea.Left && Clear(leftPoint))
            {
                side = new AnswerLayout(leftPoint, CapriBubbleTail.Right);
                return true;
            }
            if (right <= maxX && Clear(rightPoint))
            {
                side = new AnswerLayout(rightPoint, CapriBubbleTail.Left);
                return true;
            }
            side = default;
            return false;
        }

        bool wantBelow = preferredSide == "below";
        int primaryY = wantBelow ? below : above;
        int alternateY = wantBelow ? above : below;
        bool primaryFits = wantBelow ? canBelow : canAbove;
        bool alternateFits = wantBelow ? canAbove : canBelow;
        if (primaryFits)
        {
            var primary = new Point(x, primaryY);
            if (Clear(primary)) return new AnswerLayout(primary,
                wantBelow ? CapriBubbleTail.Up : CapriBubbleTail.Down);

            // A toolbar/composer above Capri often shares the bubble's
            // position. Lift the bubble above that control first, retaining
            // the accepted C4.4 raise/lower behavior near taskbar.
            if (!wantBelow && !hoverReserved.IsEmpty)
            {
                int raised = hoverReserved.Top - overlay.Height - 10;
                if (raised >= workArea.Top)
                {
                    var higher = new Point(x, raised);
                    if (Clear(higher)) return new AnswerLayout(higher,
                        CapriBubbleTail.Down);
                }
            }
        }

        // If the avatar is at the top edge, first use a left/right speech
        // bubble instead of dropping it beneath (or onto) the body.
        if (TrySide(out var lateral)) return lateral;

        // Only after both sides fail, use the alternate vertical placement.
        if (alternateFits)
        {
            var alternate = new Point(x, alternateY);
            if (Clear(alternate)) return new AnswerLayout(alternate,
                wantBelow ? CapriBubbleTail.Down : CapriBubbleTail.Up);
        }

        // A user-specified 'below' can be blocked by a hover bar too.
        // The remaining vertical space or nearby side still wins over
        // drawing through the controls.
        if (canAbove)
        {
            int raised = hoverReserved.Top - overlay.Height - 10;
            if (!hoverReserved.IsEmpty && raised >= workArea.Top)
            {
                var lifted = new Point(x, raised);
                if (Clear(lifted)) return new AnswerLayout(lifted,
                    CapriBubbleTail.Down);
            }
        }

        // Unavoidably constrained monitor: choose a clamped position that
        // minimizes coverage. Geometry never escapes the work area.
        var final = new Point(x,
            Math.Clamp(primaryY, workArea.Top, maxY));
        if (Clear(final)) return new AnswerLayout(final,
            CapriBubbleTailPolicy.Direction(new Rectangle(final, overlay), avatar));
        int afterOverlay = Math.Clamp(hoverReserved.Bottom + 10,
            workArea.Top, maxY);
        var last = new Point(x, afterOverlay);
        return new AnswerLayout(last,
            CapriBubbleTailPolicy.Direction(new Rectangle(last, overlay), avatar));
    }
}
