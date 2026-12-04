using System;

namespace Satou.Desktop;

// S11-D2B3: verified with the original Capri Desktop sprite sheets.
// Standing art exists in TWO incompatible frame families. A reaction may
// not switch families unless the user explicitly changes this preset.
internal static class CapriPoseFamily
{
    internal const string Modern = "modern";
    internal const string Classic = "classic";

    internal sealed record Specification(
        string Family, string IdleFile, int CellWidth, int IdleFrames, int IdleFps,
        string BlinkFile, int BlinkFrames, int BlinkStart,
        string MouthFile, int MouthFrames, int MouthFps);

    internal static bool IsValid(string? family) => family is Modern or Classic;

    private static readonly Specification ModernSpec = new(
        Modern, "idle.png", 116, 60, 24,
        "idle_blink.png", 8, 24, "idle_mouth.png", 5, 12);
    private static readonly Specification ClassicSpec = new(
        Classic, "idle_legacy.png", 240, 16, 8,
        "blink.png", 4, 9, "mouth.png", 5, 12);

    internal static Specification For(string family) => family switch
    {
        Modern => ModernSpec,
        Classic => ClassicSpec,
        _ => throw new ArgumentException("Unknown Capri pose family", nameof(family))
    };

    internal readonly record struct SelectedFrame(
        string Family, string BaseFile, int BaseIndex,
        string? MouthFile, int MouthIndex, bool Bounce,
        float BlendToIdle = 0f);

    // No inference or LLM input: select frames solely from validated visual
    // state and local elapsed time. Voice phases preserve body family.
    internal static SelectedFrame Select(string family, string voicePhase,
        string reactionSource, bool blinkEnabled, long elapsedMs,
        long reactionElapsedMs, int? mouthFrameOverride = null)
    {
        var spec = For(family);
        if (!CompanionBehavior.ValidPhase(voicePhase))
            throw new ArgumentException("Unknown voice phase", nameof(voicePhase));
        long ticks = Math.Max(0L, elapsedMs);
        long absoluteFrame = ticks / 1000L * spec.IdleFps +
            (ticks % 1000L) * spec.IdleFps / 1000L;
        int idleIndex = (int)(absoluteFrame % spec.IdleFrames);
        long cycle = absoluteFrame / spec.IdleFrames;
        string key = spec.IdleFile;
        int frame = idleIndex;
        bool idle = voicePhase == "idle";

        // Original Capri desktop code substitutes blink frames exactly
        // where they were authored within the idle loop, never as an
        // unrelated 240px clip over a 116px modern body.
        if (idle && reactionSource == "idle" && blinkEnabled &&
            cycle % 2L == 1L && idleIndex >= spec.BlinkStart &&
            idleIndex < spec.BlinkStart + spec.BlinkFrames)
        {
            key = spec.BlinkFile;
            frame = idleIndex - spec.BlinkStart;
        }

        // Classic has its own grin and arrival clips. Modern has no
        // compatible 116px equivalents, so it stays in its own family.
        float blendToIdle = 0f;
        if (idle && family == Classic && reactionElapsedMs >= 0)
        {
            if ((reactionSource == "avatar.clicked" && reactionElapsedMs < 900L) ||
                (reactionSource == CompanionBehavior.CapriPlayfulEvent &&
                    reactionElapsedMs < CompanionBehavior.CapriPlayfulDurationMs))
            {
                key = "grin.png";
                frame = (int)(reactionElapsedMs * 8L / 1000L);
                // No alpha blending on click. The previous blend made
                // Capri look translucent at the end of the grin reaction.
                blendToIdle = 0f;
            }
            else if (reactionSource == "avatar.summoned" &&
                     reactionElapsedMs < 14_000L / 15L)
            {
                key = "arrive.png";
                frame = (int)(reactionElapsedMs * 15L / 1000L);
                blendToIdle = FadeEnd(reactionElapsedMs, 933L, 180L);
            }
        }

        bool bob = idle && family == Modern && reactionElapsedMs >= 0 &&
            reactionElapsedMs < 900L &&
            reactionSource is ("avatar.clicked" or "avatar.summoned");
        string? mouth = voicePhase == "speaking" && mouthFrameOverride != -1
            ? spec.MouthFile : null;
        int mouthFrame = mouthFrameOverride is >= 0
            ? mouthFrameOverride.Value % spec.MouthFrames
            : (int)((ticks * spec.MouthFps / 1000L) % spec.MouthFrames);
        return new SelectedFrame(family, key, frame, mouth,
            mouthFrame, bob, blendToIdle);
    }

    // Returns 0 before the final transition and approaches 1 at its end.
    // This is render-only: neither animation timing nor AI behavior changes.
    private static float FadeEnd(long elapsed, long total, long duration) =>
        elapsed <= total - duration ? 0f :
        Math.Clamp((elapsed - (total - duration)) / (float)duration, 0f, 1f);
}
