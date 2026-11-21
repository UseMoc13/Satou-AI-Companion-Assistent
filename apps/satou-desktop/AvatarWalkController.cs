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
    internal const int SettleMs = 260;

    // Native sprite facing is user-selectable because source walk.png art
    // may arrive from different imports. Invalid values are inert.
    internal static bool FlipSprite(int direction, string? nativeFacing) =>
        direction is (-1 or 1) &&
        nativeFacing is ("right" or "left") &&
        (direction > 0) != (nativeFacing == "right");

    internal static float SettleOpacity(long elapsedMs) =>
        Math.Clamp(1f - Math.Max(0L, elapsedMs) / (float)SettleMs, 0f, 1f);

    internal bool Active { get; private set; }
    internal Point Origin { get; private set; }
    internal Point Destination { get; private set; }
    internal long StartedAt { get; private set; }
    internal int DurationMs { get; private set; }
    internal int Direction { get; private set; }
    internal bool EdgeLimited { get; private set; }

    internal bool Start(Point current, int direction, int distancePx,
        int speedPxPerSecond, Rectangle workingArea, Size window, long now)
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
        if (current.X < workingArea.Left || current.X > rightBound ||
            current.Y < workingArea.Top || current.Y > bottomBound)
            return false;

        int targetX = Math.Clamp(
            current.X + direction * distancePx,
            workingArea.Left, rightBound);
        if (targetX == current.X) return false; // Already at this edge.

        Direction = direction;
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

    internal Point Position(long now)
    {
        if (!Active) return Destination;
        if (now <= StartedAt) return Origin;
        double t = Math.Clamp((now - StartedAt) / (double)DurationMs, 0, 1);
        return new Point(
            (int)Math.Round(Origin.X + (Destination.X - Origin.X) * t),
            Origin.Y);
    }

    internal bool Finished(long now) =>
        Active && now - StartedAt >= DurationMs;

    internal void Cancel()
    {
        Active = false;
        StartedAt = 0;
        DurationMs = 0;
        Direction = 0;
        EdgeLimited = false;
    }
}
