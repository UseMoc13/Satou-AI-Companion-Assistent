using System;
using System.Drawing;

namespace Satou.Desktop;

// Pure, testable visual physics. No screen capture, files, tools, or input synthesis.
internal sealed class CapriGravityMotion
{
    private const double Acceleration = 2200.0;
    private const double MaximumSpeed = 1500.0;
    private long previousTick = -1;
    private double velocity;
    private long upperDropWindow = -1;
    private long fallStartedAt = -1;
    private int upperDropCount;

    internal bool Falling { get; private set; }
    internal long FallStartedAt => fallStartedAt;
    internal bool Floating { get; private set; }
    internal bool Hovering(long now) => Floating;

    internal void Suspend()
    {
        Falling = false;
        Floating = false;
        previousTick = -1;
        velocity = 0;
        fallStartedAt = -1;
    }

    // MouseDown suspends physics for a potential drag. A click with no
    // displacement must restore its exact pre-press mode instead of leaving
    // Floating=false / Falling=false (which silently hides floating shadow).
    internal void RestoreAfterStationaryPress(bool wasFloating,
        bool wasFalling, long now)
    {
        if (wasFloating) LockFloating();
        else if (wasFalling) BeginFall(now);
        else Land();
    }

    internal void BeginFall(long now)
    {
        Floating = false;
        Falling = true;
        previousTick = now;
        fallStartedAt = now;
        velocity = 0;
    }

    internal void Land()
    {
        Falling = false;
        Floating = false;
        previousTick = -1;
        fallStartedAt = -1;
        velocity = 0;
    }

    // Floating is a LOCKED visual mode, with no timeout. Only an explicit
    // action (e.g. teleport, summon, pose change) or deliberate reset exits.
    internal void LockFloating()
    {
        Land();
        Floating = true;
    }

    // Drag always cancels an existing floating lock. A fresh release
    // either falls or enters a NEW lock from three high releases in 15s
    // or a 12% sample. Passive floating never expires on a timer.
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
        bool selected = upperDropCount >= 3 || chance < 0.12;
        if (!selected) return false;
        upperDropCount = 0;
        upperDropWindow = -1;
        LockFloating();
        return true;
    }

    // Immediately after a drag release, allow a small contact correction
    // when the standing sprite is visually overlapping a narrow ledge.
    internal bool RecentlyReleased(long now) =>
        Falling && fallStartedAt >= 0 &&
        now >= fallStartedAt && now - fallStartedAt <= 380;

    internal int NextFeet(long now, int currentFeet)
    {
        if (!Falling || Floating) return currentFeet;
        if (previousTick < 0) { previousTick = now; return currentFeet; }
        double seconds = Math.Clamp((now - previousTick) / 1000.0, 0.0, 0.12);
        previousTick = now;
        velocity = Math.Min(MaximumSpeed, velocity + Acceleration * seconds);
        return currentFeet + Math.Max(1, (int)Math.Ceiling(velocity * seconds));
    }

    // Pure visual offsets; physics collision coordinates are unchanged.
    internal static float BobY(long now, bool floating) =>
        (float)(Math.Sin(now / (floating ? 260.0 : 450.0)) *
            (floating ? 4.5 : 2.0));
    internal static float SwayX(long now) =>
        (float)(Math.Sin(now / 710.0) * 1.7);
    internal static Point ShadowTrail(long now, bool floating, int layer)
    {
        // Follow the current bob with a gently delayed silhouette.
        float shifted = BobY(now - (layer + 1) * 170L, floating);
        float current = BobY(now, floating);
        int direction = layer % 2 == 0 ? -1 : 1;
        // V3's 4-7px offset was almost completely concealed by Capri's
        // opaque idle sheet. Keep colored outlines visibly outside the body.
        int spread = 12 + layer / 2 * 7;
        return new Point(direction * spread,
            (int)Math.Round(shifted - current + direction * (4 + layer / 2 * 2)));
    }
}
