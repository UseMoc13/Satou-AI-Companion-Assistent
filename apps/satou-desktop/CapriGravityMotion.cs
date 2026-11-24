using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure, local-only vertical movement state. This never reads screen pixels,
// sends inputs, starts an AI tool, or infers user intent.
internal sealed class CapriGravityMotion
{
    private const double Acceleration = 1150.0; // pixels/second^2
    private const double MaximumSpeed = 850.0;
    private long previousTick = -1;
    private double velocity;
    private long upperDropWindow = -1;
    private int upperDropCount;

    internal bool Falling { get; private set; }
    internal long HoverUntil { get; private set; } = -1;
    internal bool Hovering(long now) => HoverUntil >= 0 && now < HoverUntil;

    internal void Suspend()
    {
        Falling = false;
        previousTick = -1;
        velocity = 0;
        HoverUntil = -1;
    }

    internal void BeginFall(long now)
    {
        Falling = true;
        previousTick = now;
        velocity = 0;
        HoverUntil = -1;
    }

    internal void Land()
    {
        Falling = false;
        previousTick = -1;
        velocity = 0;
    }

    // Repeated deliberate releases in the upper half can hold Capri in
    // standing-idle for five seconds. A rare first upper release can also
    // trigger the same effect. The passed random sample is testable.
    internal bool Release(Point location, Size avatar, Rectangle monitor,
        long now, double chance)
    {
        BeginFall(now);
        if (monitor.Width <= 0 || monitor.Height <= 0 ||
            location.X + avatar.Width / 2 < monitor.Left ||
            location.X + avatar.Width / 2 >= monitor.Right ||
            location.Y + avatar.Height / 2 >= monitor.Top + monitor.Height / 2)
        {
            upperDropCount = 0;
            upperDropWindow = -1;
            return false;
        }
        if (upperDropWindow < 0 || now - upperDropWindow > 15000)
        {
            upperDropWindow = now;
            upperDropCount = 0;
        }
        upperDropCount++;
        bool hover = upperDropCount >= 3 || chance < 0.12;
        if (!hover) return false;
        upperDropCount = 0;
        upperDropWindow = -1;
        HoverUntil = now + 5000;
        Falling = false;
        return true;
    }

    internal int NextFeet(long now, int currentFeet)
    {
        if (!Falling || Hovering(now)) return currentFeet;
        if (previousTick < 0) { previousTick = now; return currentFeet; }
        // Clamp elapsed time so debugging pauses do not tunnel past ledges.
        double seconds = Math.Clamp((now - previousTick) / 1000.0, 0.0, 0.12);
        previousTick = now;
        velocity = Math.Min(MaximumSpeed, velocity + Acceleration * seconds);
        return currentFeet + Math.Max(1, (int)Math.Ceiling(velocity * seconds));
    }

    internal bool ExpireHover(long now)
    {
        if (HoverUntil < 0 || now < HoverUntil) return false;
        BeginFall(now);
        return true;
    }

    // Visual-only bobbing. The form location and contact feet remain fixed.
    internal static float BobY(long now, bool hovering) =>
        (float)(Math.Sin(now / (hovering ? 260.0 : 450.0)) *
            (hovering ? 4.5 : 2.0));
    internal static float SwayX(long now) =>
        (float)(Math.Sin(now / 710.0) * 1.7);
}
