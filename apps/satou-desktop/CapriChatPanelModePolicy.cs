namespace Satou.Desktop;

// Pure visual-mode contract. Legacy Satou keeps its composer and toolbar;
// Capri Answer History never exposes an input or a second submit surface.
internal static class CapriChatPanelModePolicy
{
    internal readonly record struct Layout(bool LegacyToolbar,
        bool NightHeader, bool Input, bool AnswerNavigation);

    internal static Layout For(bool isCapri, bool answerHistory) =>
        isCapri
            ? new Layout(false, true, !answerHistory, answerHistory)
            : new Layout(true, false, true, false);

    internal static int CompactGripWidth(bool isCapri,bool input,bool compact)=>
        isCapri && input && compact?24:0;

    // The All Chat toggle is inside the read-only history viewer only.
    // "Semua" shows every answer in order; "Single" restores pagination.
    internal static bool ShowAnswerNavigation(bool isCapri,
        bool answerHistory, bool allAnswers) =>
        isCapri && answerHistory && !allAnswers;

    internal static string HistoryToggleLabel(bool allAnswers) =>
        allAnswers ? "Single" : "Semua";
}
