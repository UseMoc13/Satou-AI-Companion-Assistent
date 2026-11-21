using System;
using System.Drawing;

namespace Satou.Desktop;

// S11-D3A: deliberately manual, bounded horizontal movement.
// Pure policy: no timers, OS APIs, microphone, screens or background roaming.
// The WinForms owner drives Sample() from its existing animation timer.
internal sealed class AvatarWalkController
{
    internal const int MinSpeed = 80;
    internal const int MaxSpeed = 480;
    internal const int MinDistance = 40;
    internal const int MaxDistance = 400;
    // Fast transition windows avoid extended double-sprite ghosting.
    // UI repaint cadence is separate from the native 12 FPS walk artwork.
    internal const int EnterMs = 110;
    internal const int SettleMs = 150;
    internal const int WalkRenderFps = 30;
    private const double AccelFraction = 0.18;
    private const double MaxAccelerationMs = 150;

    // A facing change is committed only after a valid user-initiated step.
    // The imported standing art is naturally left-facing; its mirror is right.
    // No movement changes to another model's source artwork.
    internal static int FacingAfterWalk(int previousFacing, int walkDirection) =>
        walkDirection is -1 or 1
            ? walkDirection
            : previousFacing is -1 or 1 ? previousFacing : -1;

    internal static bool FlipStanding(int facing) => facing == 1;

    // Native sprite facing is user-selectable because source walk.png art
    // may arrive from different imports. Invalid values are inert.
    internal static bool FlipSprite(int direction, string? nativeFacing) =>
        direction is (-1 or 1) &&
        nativeFacing is ("right" or "left") &&
        (direction > 0) != (nativeFacing == "right");

    private static float SmoothStep(float progress)
    {
        float t = Math.Clamp(progress, 0f, 1f);
        return t * t * (3f - 2f * t);
    }

    // Smooth, reversible pose weights. Both are pure functions so rendering
    // and smoke tests agree even with delayed WinForms timer ticks.
    internal static float EnterOpacity(long elapsedMs) =>
        SmoothStep(Math.Max(0L, elapsedMs) / (float)EnterMs);

    internal static float SettleOpacity(long elapsedMs) =>
        1f - SmoothStep(Math.Max(0L, elapsedMs) / (float)SettleMs);

    // Trapezoidal velocity: accelerate for the first 18% and decelerate
    // during the last 18%. Duration and total pixels stay unchanged, and
    // velocity never jumps at the start/end of a user-requested step.
    internal static double TravelProgress(double elapsedFraction,
        double accelerationFraction = AccelFraction)
    {
        double t = Math.Clamp(elapsedFraction, 0.0, 1.0);
        double a = Math.Clamp(accelerationFraction, 0.015, AccelFraction);
        if (t < a) return t * t / (2 * a * (1 - a));
        if (t > 1 - a)
        {
            double left = 1 - t;
            return 1 - left * left / (2 * a * (1 - a));
        }
        return (t - a / 2) / (1 - a);
    }

    // Vertical movement uses the last horizontal facing, not Direction=0.
    internal static int RenderFacing(int lastFacing, int direction, bool vertical) =>
        vertical ? FacingAfterWalk(lastFacing, 0) :
            FacingAfterWalk(lastFacing, direction);

    internal bool Active { get; private set; }
    internal Point Origin { get; private set; }
    internal Point Destination { get; private set; }
    internal long StartedAt { get; private set; }
    internal int DurationMs { get; private set; }
    internal int Direction { get; private set; }
    internal bool EdgeLimited { get; private set; }
    internal bool Vertical { get; private set; }
    internal int VerticalDirection { get; private set; }

    internal bool Start(Point current, int direction, int distancePx,
        int speedPxPerSecond, Rectangle workingArea, Size window, long now,
        bool freeEdges = false)
    {
        Cancel();
        if (direction is not (-1 or 1) ||
            distancePx is < MinDistance or > MaxDistance ||
            speedPxPerSecond is < MinSpeed or > MaxSpeed ||
            now < 0 || window.Width < 1 || window.Height < 1 ||
            workingArea.Width < window.Width ||
            workingArea.Height < window.Height)
            return false;

        // Refuse out-of-bounds start rather than suddenly teleporting a
        // previously dragged avatar to the edge of another monitor.
        int rightBound = workingArea.Right - window.Width;
        int bottomBound = workingArea.Bottom - window.Height;
        if (!freeEdges && (current.X < workingArea.Left || current.X > rightBound ||
            current.Y < workingArea.Top || current.Y > bottomBound))
            return false;

        int desiredX = current.X + direction * distancePx;
        int targetX = freeEdges ? desiredX : Math.Clamp(
            desiredX, workingArea.Left, rightBound);
        if (targetX == current.X) return false; // Already at this edge.

        Direction = direction;
        Vertical = false;
        VerticalDirection = 0;
        EdgeLimited = targetX != current.X + direction * distancePx;
        Origin = current;
        Destination = new Point(targetX, current.Y); // Fixed ground height.
        StartedAt = now;
        DurationMs = Math.Max(1,
            (int)Math.Ceiling(Math.Abs((double)targetX - current.X) *
                1000.0 / speedPxPerSecond));
        Active = true;
        return true;
    }

    // The vertical axis uses the same bounded timing and distance policy
    // as horizontal walking, but never falsely claims a walking pose.
    // User-facing GUI buttons are the only entry into this movement.
    internal bool StartVertical(Point current, int direction, int distancePx,
        int speedPxPerSecond, Rectangle workingArea, Size window, long now,
        bool freeEdges = false)
    {
        Cancel();
        if (direction is not (-1 or 1) ||
            distancePx is < MinDistance or > MaxDistance ||
            speedPxPerSecond is < MinSpeed or > MaxSpeed ||
            now < 0 || window.Width < 1 || window.Height < 1 ||
            workingArea.Width < window.Width ||
            workingArea.Height < window.Height)
            return false;
        int right = workingArea.Right - window.Width;
        int bottom = workingArea.Bottom - window.Height;
        if (!freeEdges && (current.X < workingArea.Left || current.X > right ||
            current.Y < workingArea.Top || current.Y > bottom))
            return false;
        int desired = current.Y + direction * distancePx;
        int targetY = freeEdges ? (direction < 0 ? desired : Math.Min(desired, Math.Max(bottom, current.Y))) :
            Math.Clamp(desired, workingArea.Top, bottom);
        if (targetY == current.Y) return false;
        Vertical = true;
        VerticalDirection = direction;
        Direction = 0;
        EdgeLimited = targetY != desired;
        Origin = current;
        Destination = new Point(current.X, targetY);
        StartedAt = now;
        DurationMs = Math.Max(1, (int)Math.Ceiling(
            Math.Abs((double)targetY - current.Y) * 1000.0 /
            speedPxPerSecond));
        Active = true;
        return true;
    }

    internal Point Position(long now)
    {
        if (!Active) return Destination;
        if (now <= StartedAt) return Origin;
        // Do not make a long (slow-speed) walk spend nearly a second
        // accelerating. Reach cruising speed within 150ms at most.
        double ramp = Math.Min(AccelFraction, MaxAccelerationMs / DurationMs);
        double t = TravelProgress((now - StartedAt) / (double)DurationMs,
            ramp);
        return new Point(
            (int)Math.Round(Origin.X + (Destination.X - Origin.X) * t),
            (int)Math.Round(Origin.Y + (Destination.Y - Origin.Y) * t));
    }

    internal bool Finished(long now) =>
        Active && now - StartedAt >= DurationMs;

    internal void Cancel()
    {
        Active = false;
        StartedAt = 0;
        DurationMs = 0;
        Direction = 0;
        Vertical = false;
        VerticalDirection = 0;
        EdgeLimited = false;
    }
}
