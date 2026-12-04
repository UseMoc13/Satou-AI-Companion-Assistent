namespace Satou.Desktop;

// A GUI-initiated Mic reply is shown through the passive Capri bubble.
// Do not automatically open the full Chat panel over the microphone timer
// or the eventual reply. Explicit user-opened Chat/All Chat always wins.
internal static class CapriMicReplyPolicy
{
    internal static bool ShouldAutoOpenChat(bool micReplyPending,
        bool chatRequestedBySettings) =>
        chatRequestedBySettings && !micReplyPending;

    internal static bool ShouldShowBubbleText(bool micReplyPending,
        bool voiceQuestionAccepted, string? text) =>
        !micReplyPending || (voiceQuestionAccepted &&
            !string.IsNullOrWhiteSpace(text) &&
            text != "Menyiapkan jawaban…");
}
