namespace Satou.Desktop;

// Pure C4 safety gate. A reply still streaming must never be auto-hidden;
// timeout starts only after a final response, and pointer hover suspends it.
internal static class CapriAnswerVisibilityPolicy
{
    internal static bool ShouldHide(bool visible, bool completed, long completedAt,
        long now, int hideSeconds, bool pointerInside) =>
        visible && completed && completedAt >= 0 && now >= completedAt &&
        hideSeconds > 0 && !pointerInside &&
        now - completedAt >= hideSeconds * 1000L;
}
