namespace Satou.Desktop;

// S15-C6.1: presentation-only layer arbitration. No chat transport, tools,
// speech recording, model routing or owner draft is ever handled here.
// Active user panels win over passive overlays; the avatar remains the anchor.
internal static class CapriUiOverlayPolicy
{
    internal static bool CanShowPassiveAnswer(
        bool capriActive, bool avatarVisible, bool dragging,
        bool teleporting, bool transitActive, bool dockExitActive,
        bool fullChatVisible, bool settingsVisible, bool radialVisible,
        bool categoryVisible) =>
        capriActive && avatarVisible && !dragging && !teleporting &&
        !transitActive && !dockExitActive && !fullChatVisible &&
        !settingsVisible && !radialVisible && !categoryVisible;

    internal static bool CanKeepQuickInput(
        bool capriActive, bool avatarVisible, bool dragging,
        bool teleporting, bool transitActive, bool dockExitActive,
        bool fullChatVisible, bool settingsVisible, bool radialVisible,
        bool categoryVisible) =>
        CanShowPassiveAnswer(
            capriActive, avatarVisible, dragging, teleporting,
            transitActive, dockExitActive, fullChatVisible,
            settingsVisible, radialVisible, categoryVisible);
}
