namespace Satou.Desktop;

/// <summary>
/// Read-only voice status and mic eligibility for the Capri Gesture page.
/// This does not start audio, camera, LLM tools or change an approval.
/// The managed Python VoiceEngine and existing mic policy remain authoritative.
/// </summary>
internal static class CapriUnifiedSessionPolicy
{
    internal static string VoiceStatus(bool managedCapri, bool voiceReady, string? voicePhase)
    {
        if (!managedCapri)
            return "VOICE · PREVIEW (Mic tidak tersedia)";
        if (!voiceReady)
            return "VOICE · Menunggu voice.ready";
        return voicePhase switch
        {
            "recording" => "VOICE · RECORDING",
            "processing" => "VOICE · Memproses audio",
            "confirming" => "VOICE · Konfirmasi transkrip",
            "speaking" => "VOICE · Capri berbicara",
            "idle" => "VOICE · Siap",
            _ => "VOICE · Status tidak diketahui"
        };
    }

    internal static bool CanUseMic(
        bool managedCapri, bool voiceReady, bool isCapri,
        bool switchingCharacter, bool studioPending, bool pendingMic,
        string? voicePhase) =>
        managedCapri && CapriMicControlPolicy.CanRequest(
            voiceReady, isCapri, switchingCharacter, studioPending,
            pendingMic, voicePhase);

    internal static string MicLabel(string? voicePhase) =>
        voicePhase == "recording" ? "KIRIM MIC" : "MULAI MIC";
}
