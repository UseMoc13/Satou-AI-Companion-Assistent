namespace Satou.Desktop;

// C4.3: final-answer bubble has a true fixed lifetime. An unfinished
// stream/review never expires. Merely hovering does not renew the deadline.
internal static class CapriAnswerVisibilityPolicy
{
    internal static bool ShouldHide(bool visible, bool completed, long completedAt,
        long now, int hideSeconds, bool pointerInside) =>
        visible && completed && completedAt >= 0 && now >= completedAt &&
        hideSeconds > 0 &&
        now - completedAt >= hideSeconds * 1000L;
}
