using System;

namespace Satou.Desktop;

// Pure stability thresholds for contact surfaces. The avatar never
// interprets a single failed HWND/icon scan as an actual removal.
internal static class CapriSeatStabilityPolicy
{
    internal const int MinimumSeatMs = 650;
    internal const int ConsecutiveMissingChecks = 3;

    // A genuine new covering intersection, NOT a focus change, triggers
    // transition. Foreground handles can change without obscuring Capri.
    internal static bool NewlyObstructed(long seatedAt, long now,
        IntPtr originalForeground, IntPtr currentForeground,
        bool overlap, bool priorOverlap) =>
        overlap && !priorOverlap &&
        now - seatedAt >= MinimumSeatMs;

    internal static bool SupportLost(long seatedAt, long now, int misses) =>
        now - seatedAt >= MinimumSeatMs &&
        misses >= ConsecutiveMissingChecks;

    // Window move/resize is NOT a newly opened covering application. Keep
    // the attached perch while geometry changes and for a short settling
    // period, without weakening the ordinary stationary occlusion rule.
    internal static bool WindowGeometryChanged(System.Drawing.Rectangle previous,
        System.Drawing.Rectangle current) =>
        !previous.IsEmpty && !current.IsEmpty && previous != current;

    internal static bool IgnoreOcclusionDuringWindowMove(long lastMovedAt,
        long now) => lastMovedAt >= 0 && now >= lastMovedAt &&
            now - lastMovedAt <= 650;

    // A confirmed WM_SHOWMINIMIZED/IsIconic result is a user-visible state,
    // not a transient GetWindowRect failure. Release immediately rather
    // than waiting for AttachedWindowLost's longer debounce.
    internal static bool ReleaseOnMinimize(bool minimized) => minimized;

    // During live Windows titlebar dragging/resize, GetWindowRect and
    // IsWindowVisible can briefly report incomplete geometry. Keep the
    // attached perch much longer than an icon snapshot's debounce, and
    // detach only on repeated missing HWND observations.
    internal static bool AttachedWindowLost(long seatedAt, long now, int misses) =>
        now - seatedAt >= 1200 && misses >= 10;
}
