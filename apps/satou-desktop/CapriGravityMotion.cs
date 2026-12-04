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

    // A release not snapped to a real surface may lock floating either by
    // configurable chance or repeated drops near the same screen point.
    // History expires in 15 seconds; distinct locations restart the streak.
    // Selection does not alter drag-facing, shadow colors, or seat ownership.
    internal bool Release(Point location, Size avatar, Rectangle monitor,
        long now, double chance, int chancePercent = 12,
        int repeatedDrops = 3, int radiusPixels = 90)
    {
        BeginFall(now);
        int centerX = location.X + avatar.Width / 2;
        int centerY = location.Y + avatar.Height / 2;
        if (monitor.Width <= 0 || monitor.Height <= 0 ||
            centerX < monitor.Left || centerX >= monitor.Right ||
            centerY < monitor.Top || centerY >= monitor.Bottom)
        {
            ResetReleaseHistory();
            return false;
        }
        chancePercent = Math.Clamp(chancePercent, 0, 100);
        repeatedDrops = Math.Clamp(repeatedDrops, 0, 10);
        radiusPixels = Math.Clamp(radiusPixels, 20, 250);
        if (upperDropWindow < 0 || now - upperDropWindow > 15000 ||
            Math.Abs(centerX - releaseCenter.X) > radiusPixels ||
            Math.Abs(centerY - releaseCenter.Y) > radiusPixels)
        {
            upperDropWindow = now;
            upperDropCount = 0;
        }
        releaseCenter = new Point(centerX, centerY);
        upperDropCount++;
        bool repeatReady = repeatedDrops > 0 && upperDropCount >= repeatedDrops;
        bool randomReady = chancePercent > 0 &&
            chance < chancePercent / 100.0;
        if (!repeatReady && !randomReady) return false;
        ResetReleaseHistory();
        LockFloating();
        return true;
    }

    private Point releaseCenter;

    private void ResetReleaseHistory()
    {
        upperDropCount = 0;
        upperDropWindow = -1;
        releaseCenter = Point.Empty;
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
