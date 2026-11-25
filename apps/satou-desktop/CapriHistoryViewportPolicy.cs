using System;

namespace Satou.Desktop;

// UI-only scroll policy. Keeps the reader's place during incremental text
// updates, while following new answers only when they were already reading
// the bottom of the combined history. No persistence or chat transport.
internal static class CapriHistoryViewportPolicy
{
    internal static bool ShouldFollowEnd(bool preserveView,
        bool combinedHistory, int offsetBefore, int limitBefore,
        int tolerance = 8) =>
        preserveView && combinedHistory &&
        (limitBefore <= 0 ||
         offsetBefore >= Math.Max(0, limitBefore - Math.Max(0, tolerance)));

    internal static int RestoredOffset(bool followEnd, int offsetBefore,
        int limitAfter) =>
        followEnd ? Math.Max(0, limitAfter)
                  : Math.Clamp(offsetBefore, 0, Math.Max(0, limitAfter));
}
