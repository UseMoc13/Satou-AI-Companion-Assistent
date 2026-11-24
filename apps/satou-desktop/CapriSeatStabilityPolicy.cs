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
}
