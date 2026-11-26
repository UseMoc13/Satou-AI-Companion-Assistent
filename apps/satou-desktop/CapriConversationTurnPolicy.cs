using System;

namespace Satou.Desktop;

// S15-C6.4: Presentation-only contract for an existing ChatPanel turn.
// An unanswered submitted prompt is still a conversation turn and should be
// visible immediately in Chat and read-only All Chat. No new storage or IPC.
internal static class CapriConversationTurnPolicy
{
    internal const string UserLabel = "KAMU";
    internal const string AssistantLabel = "CAPRI";

    internal static bool HasVisibleContent(string? question, string? answer) =>
        !string.IsNullOrWhiteSpace(question) ||
        !string.IsNullOrWhiteSpace(answer);

    internal static bool HasQuestion(string? question) =>
        !string.IsNullOrWhiteSpace(question);
}
