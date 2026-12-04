using System;

namespace Satou.Desktop;

// S11-D2B4: display-only lip timing. A voice.partial packet originates in
// Supertonic/Piper's on_chunk playback-start callback. Only its cumulative
// character LENGTH reaches this policy; no text/audio is stored or parsed.
// This estimates chunk duration; it does NOT claim waveform or phoneme sync.
internal sealed class CapriLipSync
{
    internal const string Chunk = "chunk";
    internal const string Continuous = "continuous";
    internal const string Off = "off";

    private static readonly int[] Frames = { 0, 1, 3, 2, 4, 1, 2, 0 };
    private string phase = "idle";
    private long speechStartedAt = -1;
    private long lastChunkAt = -1;
    private long activeUntil = -1;
    private int previousTextLength;
    private bool sawPlaybackChunk;

    internal static bool IsValid(string? mode) =>
        mode is Chunk or Continuous or Off;

    internal void SetPhase(string? value, long now)
    {
        if (!CompanionBehavior.ValidPhase(value)) return;
        if (value == phase) return;
        phase = value!;
        if (phase == "speaking")
        {
            speechStartedAt = now;
            return; // Keep first chunk that arrived before voice.phase.
        }
        Reset();
    }

    internal void Reset()
    {
        speechStartedAt = lastChunkAt = activeUntil = -1;
        previousTextLength = 0;
        sawPlaybackChunk = false;
    }

    internal void NotePlaybackPartial(int cumulativeCharacters, long now)
    {
        // In the existing protocol, voice.partial is published from the
        // audio playback-start callback, not from speculative LLM tokens.
        // It can race slightly ahead of the queued voice.phase event.
        if (phase is not ("processing" or "speaking") ||
            cumulativeCharacters <= previousTextLength ||
            cumulativeCharacters > 4000 || now < 0)
            return;
        int delta = cumulativeCharacters - previousTextLength;
        previousTextLength = cumulativeCharacters;
        lastChunkAt = now;
        // Approximation from TTS pacing: 60ms/character with a short lead.
        // Constrain duration so malicious/abnormal lengths cannot stall lip.
        int durationMs = Math.Clamp(delta * 60 + 180, 500, 14000);
        activeUntil = now > long.MaxValue - durationMs
            ? long.MaxValue : now + durationMs;
        sawPlaybackChunk = true;
    }

    // -1 means mouth CLOSED; otherwise an existing 5-frame overlay index.
    // If TTS backend does not publish partial chunks, phase-based fallback
    // stays active (for non-streaming TTS and playback without captions).
    internal int MouthFrame(string? mode, long now)
    {
        if (!IsValid(mode) || mode == Off || phase != "speaking" || now < 0)
            return -1;
        long origin = speechStartedAt;
        if (mode == Chunk && sawPlaybackChunk)
        {
            if (lastChunkAt < 0 || now < lastChunkAt || now >= activeUntil)
                return -1; // Quiet between estimated playback intervals.
            origin = lastChunkAt;
        }
        if (origin < 0 || now < origin) return -1;
        long elapsed = now - origin;
        int slot = (int)((elapsed / 110L) % Frames.Length);
        return Frames[slot];
    }

    internal bool HasPlaybackChunks => sawPlaybackChunk;
}
