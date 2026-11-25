namespace Satou.Desktop;

// A falling Capri is not a stable interaction target: never expose
// Chat / All / Mic action buttons until gravity finishes. The answer
// bubble may continue displaying an already-started response.
internal static class CapriHoverVisibilityPolicy
{
    internal static bool CanShowDuringMotion(bool dragging, bool falling) =>
        !dragging && !falling;
}
