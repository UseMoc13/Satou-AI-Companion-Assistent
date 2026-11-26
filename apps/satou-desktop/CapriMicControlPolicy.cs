namespace Satou.Desktop;

// Validated command eligibility only. Python VoiceEngine still decides
// whether to start/stop the single recording source.
internal static class CapriMicControlPolicy
{
    internal static bool CanRequest(bool voiceReady, bool isCapri,
        bool switchingCharacter, bool studioPending, bool pending,
        string? authoritativePhase) =>
        voiceReady && isCapri && !switchingCharacter && !studioPending &&
        !pending && (authoritativePhase is "idle" or "recording");

    internal const int PendingTimeoutMilliseconds = 5000;
}
