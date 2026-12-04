namespace Satou.Desktop;

// Keep manually placed Capri Chat at the same TOP edge while new speech
// changes its adaptive height. Legacy Satou remains bottom-anchored.
// All Chat is fixed-height and never moves for a voice update.
internal static class CapriChatReflowPolicy
{
    internal static int TopForAdaptiveResize(bool isCapri,
        int currentTop, int anchorBottom, int newHeight) =>
        isCapri ? currentTop : anchorBottom - newHeight;
}
