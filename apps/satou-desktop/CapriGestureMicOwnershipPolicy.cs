using System;

namespace Satou.Desktop;

/// <summary>
/// G23.0 PRE-FLIGHT ONLY: pure Mic gesture ownership contract.
/// DOES NOT wire gestures to VoiceEngine, publish a request, record audio,
/// make keyboard events or grant camera/Mic consent. capri_mic_hold
/// intentionally remains excluded from executable gesture mapping.
/// </summary>
internal static class CapriGestureMicOwnershipPolicy
{
    internal const int MinStablePoseMilliseconds = 300;
    internal const int MinSubmitCaptureMilliseconds = 500;

    // A gesture is never permission to toggle a manually owned F9
    // recording. Both local per-session gesture consent and an independent
    // user-approved MIC capability are necessary, not sufficient.
    internal static bool CanPrepareStart(
        Guid gestureSessionId,
        Guid micRequestId,
        bool gestureSessionConsented,
        bool micCapabilityConsented,
        bool exactHoldOnlyMapping,
        int stablePoseMilliseconds,
        bool managedCapri,
        bool isCapriCharacter,
        bool voiceReady,
        bool switchingCharacter,
        bool studioPending,
        bool guiMicPending,
        bool gestureMicPending,
        string? authoritativeVoicePhase)
    {
        return gestureSessionId != Guid.Empty &&
               micRequestId != Guid.Empty &&
               gestureSessionId != micRequestId &&
               gestureSessionConsented && micCapabilityConsented &&
               exactHoldOnlyMapping &&
               stablePoseMilliseconds >= MinStablePoseMilliseconds &&
               stablePoseMilliseconds <= 15000 &&
               managedCapri && isCapriCharacter && voiceReady &&
               !switchingCharacter && !studioPending &&
               !guiMicPending && !gestureMicPending &&
               authoritativeVoicePhase == "idle";
    }

    // The future VoiceEngine, not the gesture process, must mint the
    // authoritative voiceOwnerToken and return an explicit accepted ACK.
    // A recording phase alone proves nothing about who owns the Mic.
    internal static CapriGestureMicOwner? AcceptVoiceOwnerAck(
        Guid expectedGestureSessionId,
        Guid expectedMicRequestId,
        Guid ackGestureSessionId,
        Guid ackMicRequestId,
        Guid voiceOwnerToken,
        bool accepted,
        string? authoritativeVoicePhase,
        long recordingBeganMilliseconds)
    {
        if (expectedGestureSessionId == Guid.Empty ||
            expectedMicRequestId == Guid.Empty ||
            voiceOwnerToken == Guid.Empty ||
            expectedGestureSessionId == expectedMicRequestId ||
            voiceOwnerToken == expectedGestureSessionId ||
            voiceOwnerToken == expectedMicRequestId ||
            ackGestureSessionId != expectedGestureSessionId ||
            ackMicRequestId != expectedMicRequestId ||
            !accepted ||
            authoritativeVoicePhase != "recording" ||
            recordingBeganMilliseconds < 0)
            return null;
        return new CapriGestureMicOwner(
            expectedGestureSessionId, expectedMicRequestId,
            voiceOwnerToken, recordingBeganMilliseconds);
    }

    // Output is only an INTENT for the future trusted VoiceEngine owner
    // protocol. Do not translate this to a general 'toggle' of the
    // current mic: that could stop a manual F9 session unexpectedly.
    internal static CapriGestureMicEndIntent OnPoseReleased(
        CapriGestureMicOwner? owner,
        Guid currentGestureSessionId,
        Guid currentVoiceOwnerToken,
        long nowMilliseconds,
        bool poseReleasedOrLost,
        bool emergencyStop,
        bool voiceBridgeConnected,
        string? authoritativeVoicePhase)
    {
        if (owner is null ||
            owner.GestureSessionId == Guid.Empty ||
            owner.VoiceOwnerToken == Guid.Empty ||
            owner.GestureSessionId != currentGestureSessionId ||
            owner.VoiceOwnerToken != currentVoiceOwnerToken ||
            !voiceBridgeConnected ||
            authoritativeVoicePhase != "recording" ||
            nowMilliseconds < owner.RecordingBeganMilliseconds ||
            (!poseReleasedOrLost && !emergencyStop))
            return CapriGestureMicEndIntent.None;

        var elapsed = nowMilliseconds - owner.RecordingBeganMilliseconds;
        if (emergencyStop || elapsed < MinSubmitCaptureMilliseconds)
            return CapriGestureMicEndIntent.CancelOwnerOnly;
        return CapriGestureMicEndIntent.SubmitOwnerOnly;
    }
}

internal sealed record CapriGestureMicOwner(
    Guid GestureSessionId,
    Guid MicRequestId,
    Guid VoiceOwnerToken,
    long RecordingBeganMilliseconds);

internal enum CapriGestureMicEndIntent
{
    None,
    SubmitOwnerOnly,
    CancelOwnerOnly
}
